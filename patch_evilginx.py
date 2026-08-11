#!/usr/bin/env python3
"""patch_evilginx.py — Remove / replace evilginx2 built-in fingerprints.

Two fingerprints are patched:
  1. X-Evilginx header  — injected into every proxied request (core/http_proxy.go)
  2. TLS Root CA strings — "Evilginx Signature Trust Co." / "Evilginx Super-Evil Root CA"
     (core/certdb.go)

Modes
-----
  remove  Strip the header injection entirely; replace cert strings with neutral values.
  poly    Replace with randomly generated convincing-looking values (default).
  custom  Use values you supply via --header / --org / --cn.

Examples
--------
  python patch_evilginx.py                          # poly, default
  python patch_evilginx.py --mode remove
  python patch_evilginx.py --mode poly --seed 42
  python patch_evilginx.py --mode custom \\
      --header "X-Forwarded-Host" \\
      --org "Let's Encrypt Authority" \\
      --cn "R3"
"""

from __future__ import annotations

import argparse
import random
import re
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths (relative to this script → works wherever the repo is checked out)
# ---------------------------------------------------------------------------

HERE        = Path(__file__).parent
HTTP_PROXY  = HERE / "core" / "http_proxy.go"
CERTDB      = HERE / "core" / "certdb.go"

# ---------------------------------------------------------------------------
# Polymorphic name pools
# ---------------------------------------------------------------------------

_HEADER_PREFIXES = [
    "X-Request", "X-Forwarded", "X-Real", "X-Client", "X-Origin",
    "X-Proxy", "X-Gateway", "X-Load", "X-Cache", "X-Edge",
    "X-Backend", "X-Upstream", "X-Service", "X-Auth", "X-Trace",
]
_HEADER_SUFFIXES = [
    "Host", "Id", "Token", "Key", "Version", "Info", "Tag",
    "Source", "Context", "Signature", "Nonce", "Ref", "Path",
]

_CA_ORGS = [
    "DigiCert Inc",
    "Sectigo Limited",
    "GlobalSign nv-sa",
    "Entrust, Inc.",
    "IdenTrust",
    "Let's Encrypt",
    "Comodo CA Limited",
    "GeoTrust Inc.",
    "Thawte, Inc.",
    "ISRG",
    "SSL.com",
    "SwissSign AG",
    "QuoVadis Limited",
    "Trustwave Holdings, Inc.",
    "Network Solutions L.L.C.",
]

_CA_CNS = [
    "DigiCert Global Root CA",
    "Sectigo RSA Domain Validation Secure Server CA",
    "GlobalSign Root CA",
    "Entrust Root Certification Authority",
    "IdenTrust DST Root CA X3",
    "ISRG Root X1",
    "Comodo RSA Certification Authority",
    "GeoTrust Primary Certification Authority",
    "Thawte TLS RSA CA G1",
    "SSL.com Root Certification Authority RSA",
    "USERTrust RSA Certification Authority",
    "QuoVadis Root CA 2 G3",
    "Amazon Root CA 1",
    "Microsoft RSA Root Certificate Authority 2017",
    "Baltimore CyberTrust Root",
]


def _poly_header(rng: random.Random) -> str:
    return f"{rng.choice(_HEADER_PREFIXES)}-{rng.choice(_HEADER_SUFFIXES)}"


def _poly_org(rng: random.Random) -> str:
    return rng.choice(_CA_ORGS)


def _poly_cn(rng: random.Random) -> str:
    return rng.choice(_CA_CNS)


# ---------------------------------------------------------------------------
# Patchers
# ---------------------------------------------------------------------------

def patch_http_proxy(src: str, mode: str, header: str) -> str:
    """Patch core/http_proxy.go.

    remove : delete the two req.Header.Set(p.getHomeDir(), ...) lines
             and make getHomeDir() return "" (dead function, unused).
    poly / custom : rewrite getHomeDir() to return the chosen header name
                    as a plain string literal (no more obfuscation).
    """
    if mode == "remove":
        # Remove the two call sites
        src = re.sub(
            r'\n\t+req\.Header\.Set\(p\.getHomeDir\(\),\s*o_host\)',
            '',
            src,
        )
        # Make getHomeDir() a no-op returning empty string
        src = re.sub(
            r'(func \(p \*HttpProxy\) getHomeDir\(\) string \{)[^\}]+\}',
            r'\1\n\treturn ""\n}',
            src,
        )
    else:
        # Replace the obfuscated construction with a plain literal
        src = re.sub(
            r'(func \(p \*HttpProxy\) getHomeDir\(\) string \{)[^\}]+\}',
            f'\\1\n\treturn "{header}"\n}}',
            src,
        )
    return src


def patch_certdb(src: str, mode: str, org: str, cn: str) -> str:
    """Patch core/certdb.go — replace or neutralise CA org / CN strings."""
    if mode == "remove":
        org = "Certificate Authority"
        cn  = "Root CA"

    # Organization field appears twice
    src = src.replace(
        '"Evilginx Signature Trust Co."',
        f'"{org}"',
    )
    # CommonName appears once (the Root CA CN)
    src = src.replace(
        '"Evilginx Super-Evil Root CA"',
        f'"{cn}"',
    )
    return src


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Patch evilginx2 fingerprints (X-Evilginx header + TLS cert strings).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument(
        "--mode", choices=["remove", "poly", "custom"], default="poly",
        help="Patch mode (default: poly)",
    )
    p.add_argument(
        "--seed", type=int, default=None,
        help="RNG seed for reproducible poly output",
    )
    p.add_argument(
        "--header", default="",
        metavar="NAME",
        help="[custom] HTTP header name to use instead of X-Evilginx",
    )
    p.add_argument(
        "--org", default="",
        metavar="ORG",
        help="[custom] TLS cert Organization field",
    )
    p.add_argument(
        "--cn", default="",
        metavar="CN",
        help="[custom] TLS cert Root CA CommonName",
    )
    p.add_argument(
        "--dry-run", action="store_true",
        help="Print patched content to stdout, do not write files",
    )
    p.add_argument(
        "--repo", default=str(HERE), metavar="PATH",
        help="Path to evilginx2 repo root (default: directory of this script)",
    )
    return p.parse_args()


def main() -> int:
    args = parse_args()

    repo     = Path(args.repo)
    proxy_f  = repo / "core" / "http_proxy.go"
    certdb_f = repo / "core" / "certdb.go"

    for f in (proxy_f, certdb_f):
        if not f.exists():
            print(f"[patch] ERROR: {f} not found — is --repo pointing at the evilginx2 root?",
                  file=sys.stderr)
            return 1

    rng = random.Random(args.seed)

    # --- resolve values -------------------------------------------------------
    mode = args.mode

    if mode == "poly":
        header = _poly_header(rng)
        org    = _poly_org(rng)
        cn     = _poly_cn(rng)
    elif mode == "custom":
        header = args.header or _poly_header(rng)
        org    = args.org    or _poly_org(rng)
        cn     = args.cn     or _poly_cn(rng)
    else:  # remove
        header = org = cn = ""

    # --- apply patches --------------------------------------------------------
    proxy_src  = proxy_f.read_text()
    certdb_src = certdb_f.read_text()

    patched_proxy  = patch_http_proxy(proxy_src,  mode, header)
    patched_certdb = patch_certdb(certdb_src, mode, org, cn)

    # --- verify patches were effective ----------------------------------------
    if mode != "remove":
        if "X-Evilginx" in patched_proxy or "getHomeDir" in patched_proxy and "X-E" in patched_proxy:
            # getHomeDir() rewrite may still contain the function name — check construction
            if 'strings.Replace(HOME_DIR, ".e", "X-E", 1)' in patched_proxy:
                print("[patch] WARNING: X-Evilginx obfuscated construction still present",
                      file=sys.stderr)
    if "Evilginx Signature Trust Co." in patched_certdb:
        print("[patch] WARNING: cert org string still present in certdb.go", file=sys.stderr)
    if "Evilginx Super-Evil Root CA" in patched_certdb:
        print("[patch] WARNING: cert CN string still present in certdb.go", file=sys.stderr)

    # --- output ---------------------------------------------------------------
    if args.dry_run:
        print(f"=== {proxy_f} ===")
        print(patched_proxy)
        print(f"=== {certdb_f} ===")
        print(patched_certdb)
        return 0

    proxy_f.write_text(patched_proxy)
    certdb_f.write_text(patched_certdb)

    print(f"[patch] mode={mode}")
    if mode != "remove":
        print(f"[patch] X-Evilginx header → {header!r}")
        print(f"[patch] cert org           → {org!r}")
        print(f"[patch] cert Root CA CN    → {cn!r}")
    else:
        print("[patch] X-Evilginx header  → REMOVED (getHomeDir returns empty string)")
        print('[patch] cert org           → "Certificate Authority"')
        print('[patch] cert Root CA CN    → "Root CA"')
    print(f"[patch] patched: {proxy_f}")
    print(f"[patch] patched: {certdb_f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
