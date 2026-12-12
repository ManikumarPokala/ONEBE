#!/usr/bin/env python3
"""Offline Terraform IaC policy & cost-guard validation (ADR 0003, 0005, 0008, 0009; E19).

Runs locally and in CI with zero GCP credentials, checking HCL structural integrity and
enforcing mandatory scale-to-zero, backup, budget, and security invariants before Phase 7 apply:

    python3 scripts/check_infra_policies.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TERRAFORM_ROOT = ROOT / "infra" / "terraform"

REQUIRED_MODULE_FILES = (
    "versions.tf",
    "variables.tf",
    "apis.tf",
    "network.tf",
    "iam.tf",
    "storage.tf",
    "database.tf",
    "secrets.tf",
    "artifact_registry.tf",
    "cloud_run.tf",
    "batch_spot.tf",
    "monitoring.tf",
    "outputs.tf",
)
REQUIRED_ENVS = ("staging", "production")
REQUIRED_ENV_FILES = (
    "main.tf",
    "variables.tf",
    "outputs.tf",
    "terraform.tfvars.example",
    "backend.tf.example",
)

SECRET_ASSIGNMENT_RE = re.compile(
    r"""(?i)\b(password|secret_data|client_secret|session_secret|private_key)\s*=\s*"([^"]+)" """
    .strip()
)
SAFE_PLACEHOLDER_PATTERNS = ("replace", "your-", "example", "000000")


def _strip_hcl_comments_and_strings(text: str) -> str:
    """Return HCL skeleton with comments and simple quoted strings blanked for brace balance."""
    out: list[str] = []
    i = 0
    n = len(text)
    in_string = False
    in_block_comment = False
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if in_block_comment:
            if ch == "*" and nxt == "/":
                in_block_comment = False
                i += 2
                continue
            i += 1
            continue
        if in_string:
            if ch == "\\":
                i += 2
                continue
            if ch == '"':
                in_string = False
            i += 1
            continue
        if ch == "#" or (ch == "/" and nxt == "/"):
            while i < n and text[i] != "\n":
                i += 1
            continue
        if ch == "/" and nxt == "*":
            in_block_comment = True
            i += 2
            continue
        if ch == '"':
            in_string = True
            i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def check_hcl_braces(path: Path, text: str) -> list[str]:
    skeleton = _strip_hcl_comments_and_strings(text)
    depth = 0
    for ch in skeleton:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth < 0:
                return [f"{path}: unexpected closing brace '}}'"]
    if depth != 0:
        return [f"{path}: unclosed brace block (remaining depth {depth})"]
    return []


def extract_resource_block(text: str, resource_type: str, resource_name: str) -> str:
    """Extract a Terraform resource body by balanced braces rather than text ordering."""
    header = re.search(
        rf'resource\s+"{re.escape(resource_type)}"\s+"{re.escape(resource_name)}"\s*\{{',
        text,
    )
    if not header:
        return ""
    start = header.end() - 1
    depth = 0
    for idx in range(start, len(text)):
        ch = text[idx]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[header.start() : idx + 1]
    return ""


def validate_terraform_tree(tf_root: Path = TERRAFORM_ROOT) -> list[str]:
    problems: list[str] = []
    module_dir = tf_root / "modules" / "onebe_env"
    if not module_dir.is_dir():
        return [f"Missing module directory: {module_dir}"]

    for name in REQUIRED_MODULE_FILES:
        if not (module_dir / name).is_file():
            problems.append(f"Missing required module file: {module_dir / name}")

    for env in REQUIRED_ENVS:
        env_dir = tf_root / "environments" / env
        if not env_dir.is_dir():
            problems.append(f"Missing environment directory: {env_dir}")
            continue
        for name in REQUIRED_ENV_FILES:
            if not (env_dir / name).is_file():
                problems.append(f"Missing required environment file: {env_dir / name}")

    if problems:
        return problems

    for tf_file in sorted(tf_root.rglob("*.tf")):
        text = tf_file.read_text(encoding="utf-8")
        problems.extend(check_hcl_braces(tf_file.relative_to(tf_root), text))
        for match in SECRET_ASSIGNMENT_RE.finditer(text):
            val = match.group(2).lower()
            if "${" in val:
                continue
            if not any(marker in val for marker in SAFE_PLACEHOLDER_PATTERNS):
                problems.append(
                    f"{tf_file.relative_to(tf_root)}: hardcoded secret assignment for {match.group(1)}"
                )

    cloud_run_text = (module_dir / "cloud_run.tf").read_text(encoding="utf-8")
    min_counts = [int(m) for m in re.findall(r"min_instance_count\s*=\s*(\d+)", cloud_run_text)]
    if not min_counts or any(count != 0 for count in min_counts):
        problems.append("cloud_run.tf: all Cloud Run services must set min_instance_count = 0")

    vllm_block = extract_resource_block(cloud_run_text, "google_cloud_run_v2_service", "vllm")
    if not vllm_block:
        problems.append("cloud_run.tf: missing google_cloud_run_v2_service.vllm")
    else:
        for required_regex, reason in (
            (r"max_instance_count\s*=\s*1\b", "vLLM GPU service must enforce max_instance_count = 1"),
            (
                r"gpu_zonal_redundancy_disabled\s*=\s*true\b",
                "vLLM GPU service must disable zonal redundancy (ADR 0009)",
            ),
            (
                r'ingress\s*=\s*"INGRESS_TRAFFIC_INTERNAL_ONLY"',
                "vLLM GPU service must use INGRESS_TRAFFIC_INTERNAL_ONLY",
            ),
            (r'accelerator\s*=\s*"nvidia-l4"', "vLLM GPU service must target nvidia-l4"),
        ):
            if not re.search(required_regex, vllm_block):
                problems.append(f"cloud_run.tf: {reason}")

    if "vpc_access" not in cloud_run_text or 'egress = "ALL_TRAFFIC"' not in cloud_run_text:
        problems.append("cloud_run.tf: API and worker must attach Direct VPC Egress (ALL_TRAFFIC)")
    if "ONEBE_GOOGLE_REDIRECT_URI" not in cloud_run_text:
        problems.append("cloud_run.tf: API service must set ONEBE_GOOGLE_REDIRECT_URI")
    if "ONEBE_WORKER_JOB_NAME" not in cloud_run_text:
        problems.append("cloud_run.tf: API service must set ONEBE_WORKER_JOB_NAME")

    db_text = (module_dir / "database.tf").read_text(encoding="utf-8")
    for required_fragment, reason in (
        ("POSTGRES_16", "database.tf must use POSTGRES_16"),
        ("point_in_time_recovery_enabled = true", "database.tf must enable PITR"),
        ("backup_configuration", "database.tf must enable automated daily backups"),
    ):
        if required_fragment not in db_text:
            problems.append(f"database.tf: {reason}")

    storage_text = (module_dir / "storage.tf").read_text(encoding="utf-8")
    if len(re.findall(r'public_access_prevention\s*=\s*"enforced"', storage_text)) < 2:
        problems.append("storage.tf: all GCS buckets must enforce public_access_prevention")
    if len(re.findall(r"versioning\s*\{[^}]*enabled\s*=\s*true", storage_text, re.DOTALL)) < 2:
        problems.append("storage.tf: all GCS buckets must enable object versioning")

    iam_text = (module_dir / "iam.tf").read_text(encoding="utf-8")
    if "web_public_invoker" not in iam_text or "api_public_invoker" not in iam_text:
        problems.append("iam.tf: web and api require explicit Cloud Run invoker IAM grants")
    if "api_runs_worker" not in iam_text:
        problems.append("iam.tf: api SA requires roles/run.invoker on worker job")

    monitoring_text = (module_dir / "monitoring.tf").read_text(encoding="utf-8")
    for required_fragment, reason in (
        ('resource "google_billing_budget"', "monitoring.tf must define google_billing_budget"),
        ("threshold_percent = 0.5", "monitoring.tf budget must include 50% threshold"),
        ("threshold_percent = 0.9", "monitoring.tf budget must include 90% threshold"),
        ("threshold_percent = 1.0", "monitoring.tf budget must include 100% threshold"),
        ("FORECASTED_SPEND", "monitoring.tf budget must include 100% forecasted alert"),
    ):
        if required_fragment not in monitoring_text:
            problems.append(f"monitoring.tf: {reason}")

    prod_main = (tf_root / "environments" / "production" / "main.tf").read_text(encoding="utf-8")
    if not re.search(r"deletion_protection\s*=\s*true", prod_main):
        problems.append("environments/production/main.tf must set deletion_protection = true")

    return problems


def main() -> int:
    problems = validate_terraform_tree()
    if problems:
        for problem in problems:
            print(f"FAIL: {problem}", file=sys.stderr)
        return 1
    print(f"Infra policy check passed: {TERRAFORM_ROOT.relative_to(ROOT)} passes all cost/safety gates.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
