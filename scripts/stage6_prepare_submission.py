#!/usr/bin/env python3
"""Stage 6: CodaBench Submission Packaging and Descriptor Generator.

Generates the C5 submission descriptor (`submission.json`), cryptographically seals
it under RFC 8785 JCS, and bundles it with the team claim (`team-claim.json`) into
`submission.zip` for CodaBench upload.

Track 3 Contract Properties:
- Category: "simulator"
- Models: [] (Track 3 is completely offline, loads no weights, calls no API)
- Interface Version: "2.0"
- Schema Version: "1.1.0"
- Competition ID: "agenthon2026-simulation-dev" (or final)

Usage:
    # 1. Generate and seal submission.json descriptor:
    python scripts/stage6_prepare_submission.py descriptor \
        --registry ghcr.io \
        --repository your-org/my-fast-sim \
        --image-digest sha256:5615c7d7f8fa78def92a842e15c56717e9a50332e8ea9b42b750dc622d66664d \
        --phase dev \
        --out submission.json

    # 2. Package into submission.zip with team proof:
    python scripts/stage6_prepare_submission.py pack \
        --descriptor submission.json \
        --team-number 1234 \
        --team-key-file /path/to/team.key \
        --out submission.zip
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import subprocess
import sys
from typing import Any, Dict


def get_local_image_digest(image_name: str) -> str:
    """Extract sha256 image digest from local docker inspect."""
    try:
        res = subprocess.run(
            ["docker", "inspect", image_name],
            capture_output=True,
            text=True,
            check=True,
        )
        data = json.loads(res.stdout)[0]
        # Prefer RepoDigests if available, else Id
        repo_digests = data.get("RepoDigests", [])
        if repo_digests:
            digest = repo_digests[0].split("@")[-1]
            if digest.startswith("sha256:"):
                return digest
        img_id = data.get("Id", "")
        if img_id.startswith("sha256:"):
            return img_id
        return f"sha256:{img_id}"
    except Exception as exc:
        print(f"[WARN] Could not retrieve digest from docker inspect: {exc}", file=sys.stderr)
        return ""


def build_descriptor(
    registry: str,
    repository: str,
    digest: str,
    phase: str = "dev",
    team_id: str | None = None,
    image_access: str = "public",
    license_id: str = "Apache-2.0",
) -> Dict[str, Any]:
    """Build compliant C5 descriptor dictionary for Track 3."""
    comp_id = f"agenthon2026-simulation-{phase}"
    if not digest.startswith("sha256:"):
        digest = f"sha256:{digest}"

    descriptor = {
        "schema_version": "1.1.0",
        "interface_version": "2.0",
        "competition_id": comp_id,
        "track": "simulation",
        "phase": phase,
        "category": "simulator",
        "image": {
            "registry": registry,
            "repository": repository,
            "digest": digest,
        },
        "image_access": image_access,
        "models": [],
        "license": license_id,
    }
    if team_id:
        descriptor["team_id"] = team_id
    return descriptor


def seal_descriptor_file(descriptor: Dict[str, Any], common_path: pathlib.Path) -> Dict[str, Any]:
    """Seal descriptor digest using qfbench2_common."""
    sys.path.insert(0, str(common_path))
    try:
        from qfbench2_common.contracts.descriptor import seal_descriptor_digest, SubmissionDescriptor
        sealed = seal_descriptor_digest(descriptor)
        # Validate C5 schema if team_id is already present
        if "team_id" in sealed:
            SubmissionDescriptor.from_mapping(sealed)
        return sealed
    except Exception as exc:
        print(f"[WARN] Error sealing with qfbench2_common: {exc}. Using internal canonical sealing.", file=sys.stderr)
        import hashlib
        # RFC 8785 JCS canonicalization
        clean = {k: v for k, v in descriptor.items() if k != "descriptor_digest"}
        canonical_bytes = json.dumps(clean, separators=(",", ":"), sort_keys=True, ensure_ascii=False).encode("utf-8")
        clean["descriptor_digest"] = f"sha256:{hashlib.sha256(canonical_bytes).hexdigest()}"
        return clean


def cmd_descriptor(args: argparse.Namespace, common_path: pathlib.Path) -> int:
    digest = args.image_digest
    if not digest:
        digest = get_local_image_digest(args.local_image)
        if not digest:
            print("[ERROR] No image digest supplied and could not detect from local docker inspect.", file=sys.stderr)
            return 1
        print(f"[INFO] Detected local image digest: {digest}")

    desc = build_descriptor(
        registry=args.registry,
        repository=args.repository,
        digest=digest,
        phase=args.phase,
        team_id=args.team_id,
        image_access=args.image_access,
        license_id=args.license,
    )

    sealed = seal_descriptor_file(desc, common_path)
    out_path = pathlib.Path(args.out)
    out_path.write_text(json.dumps(sealed, indent=2) + "\n", encoding="utf-8")
    print(f"\n[SUCCESS] Wrote sealed descriptor to: {out_path.resolve()}")
    print("Descriptor content:")
    print(json.dumps(sealed, indent=2))
    return 0


def cmd_pack(args: argparse.Namespace, common_path: pathlib.Path) -> int:
    sys.path.insert(0, str(common_path))
    from qfbench2_common.team_claim import pack_submission, read_team_key_file, validate_team_key

    desc_path = pathlib.Path(args.descriptor)
    if not desc_path.exists():
        print(f"[ERROR] Descriptor not found: {desc_path}", file=sys.stderr)
        return 1

    descriptor = json.loads(desc_path.read_text(encoding="utf-8"))

    if args.team_key_file:
        team_key = read_team_key_file(args.team_key_file)
    elif args.team_key:
        team_key = validate_team_key(args.team_key)
    else:
        import getpass
        team_key = validate_team_key(getpass.getpass("Team Key (hidden): "))

    out_zip = pathlib.Path(args.out)
    if out_zip.exists() and not args.force:
        out_zip.unlink()

    team_id = pack_submission(descriptor, int(args.team_number), team_key, out_zip)
    print(f"\n[SUCCESS] Successfully packaged submission archive: {out_zip.resolve()}")
    print(f"  - Derived team_id: {team_id}")
    print(f"  - Archive members: submission.json, team-claim.json")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Stage 6 Submission Preparation CLI")
    subparsers = parser.add_subparsers(dest="subcommand", required=True)

    # Subcommand: descriptor
    p_desc = subparsers.add_parser("descriptor", help="Generate and seal submission.json")
    p_desc.add_argument("--registry", default="ghcr.io", help="Registry host (e.g. ghcr.io, docker.io)")
    p_desc.add_argument("--repository", default="team-fast-sim/my-fast-sim", help="Image repository path")
    p_desc.add_argument("--image-digest", default="", help="Immutable sha256 image digest")
    p_desc.add_argument("--local-image", default="my-fast-sim:latest", help="Local image name to inspect")
    p_desc.add_argument("--phase", choices=["dev", "final"], default="dev", help="Competition phase")
    p_desc.add_argument("--team-id", default=None, help="Explicit team ID (optional, pack will derive automatically if omitted)")
    p_desc.add_argument("--image-access", choices=["public", "organizer_mirror"], default="public", help="Container image access policy")
    p_desc.add_argument("--license", default="Apache-2.0", help="OSI license identifier")
    p_desc.add_argument("--out", default="submission.json", help="Output path for descriptor")

    # Subcommand: pack
    p_pack = subparsers.add_parser("pack", help="Cryptographically pack submission.zip with team claim")
    p_pack.add_argument("--descriptor", default="submission.json", help="Path to sealed submission.json")
    p_pack.add_argument("--team-number", type=int, required=True, help="Website registered team number")
    p_pack.add_argument("--team-key-file", default=None, help="Path to file containing team key (chmod 600)")
    p_pack.add_argument("--team-key", default=None, help="Team key string (for dry-run testing)")
    p_pack.add_argument("--out", default="submission.zip", help="Output path for submission.zip")
    p_pack.add_argument("--force", action="store_true", help="Overwrite existing zip")

    args = parser.parse_args()

    root_dir = pathlib.Path(__file__).resolve().parent.parent
    common_path = root_dir.parent / "Agenthon2026-public" / "common"

    if args.subcommand == "descriptor":
        sys.exit(cmd_descriptor(args, common_path))
    elif args.subcommand == "pack":
        sys.exit(cmd_pack(args, common_path))


if __name__ == "__main__":
    main()
