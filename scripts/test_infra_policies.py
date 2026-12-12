"""Unit tests for offline Terraform IaC policy validation."""

from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_infra_policies  # noqa: E402


class InfraPolicyTests(unittest.TestCase):
    def test_repo_terraform_tree_passes_all_gates(self) -> None:
        self.assertEqual(check_infra_policies.validate_terraform_tree(), [])

    def test_rejects_always_on_cloud_run_instance(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "terraform"
            shutil.copytree(check_infra_policies.TERRAFORM_ROOT, copy)
            cloud_run = copy / "modules" / "onebe_env" / "cloud_run.tf"
            cloud_run.write_text(
                cloud_run.read_text(encoding="utf-8").replace(
                    "min_instance_count = 0", "min_instance_count = 1", 1
                ),
                encoding="utf-8",
            )
            problems = check_infra_policies.validate_terraform_tree(copy)
            self.assertTrue(any("min_instance_count = 0" in item for item in problems))

    def test_rejects_production_without_deletion_protection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "terraform"
            shutil.copytree(check_infra_policies.TERRAFORM_ROOT, copy)
            prod_main = copy / "environments" / "production" / "main.tf"
            prod_main.write_text(
                prod_main.read_text(encoding="utf-8").replace(
                    "deletion_protection            = true",
                    "deletion_protection            = false",
                ),
                encoding="utf-8",
            )
            problems = check_infra_policies.validate_terraform_tree(copy)
            self.assertTrue(any("deletion_protection = true" in item for item in problems))

    def test_rejects_unbalanced_hcl_braces(self) -> None:
        problems = check_infra_policies.check_hcl_braces(
            Path("broken.tf"), 'resource "a" "b" {\n  name = "ok }"\n'
        )
        self.assertEqual(len(problems), 1)

    def test_rejects_missing_vpc_access_and_hardcoded_secret_literal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "terraform"
            shutil.copytree(check_infra_policies.TERRAFORM_ROOT, copy)
            cloud_run = copy / "modules" / "onebe_env" / "cloud_run.tf"
            cloud_run.write_text(
                cloud_run.read_text(encoding="utf-8").replace("vpc_access", "unused_block"),
                encoding="utf-8",
            )
            secrets = copy / "modules" / "onebe_env" / "secrets.tf"
            secrets.write_text(
                secrets.read_text(encoding="utf-8") + '\npassword = "super-secret-literal"\n',
                encoding="utf-8",
            )
            problems = check_infra_policies.validate_terraform_tree(copy)
            self.assertTrue(any("Direct VPC Egress" in item for item in problems))
            self.assertTrue(any("hardcoded secret assignment" in item for item in problems))


if __name__ == "__main__":
    unittest.main()
