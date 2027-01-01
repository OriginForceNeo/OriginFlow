"""OriginForce 当前组织 snapshot 的只读契约与变异测试。"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest
import yaml

import schema_common as sc
from team_snapshot_contract import assert_snapshot_invariants


def originforce_root() -> Path:
    root = Path(os.environ.get("ORIGINFORCE_ROOT", sc.ORIGINFORCE_ROOT))
    if not (root / "docs" / "team-schema.yaml").is_file():
        pytest.skip(f"OriginForce sibling 不存在: {root}")
    return root


def copy_contract_tree(source: Path, target: Path) -> Path:
    """只复制校验所需的 schema、身份包与生成物，排除 .git 和运行时目录。"""
    (target / "docs").mkdir(parents=True)
    shutil.copytree(source / "agents", target / "agents")
    shutil.copytree(source / "docs" / "generated", target / "docs" / "generated")
    shutil.copy2(source / "docs" / "team-schema.yaml",
                 target / "docs" / "team-schema.yaml")
    return target


def test_current_main_snapshot_matches_agents_and_generated_assets():
    summary = assert_snapshot_invariants(originforce_root())
    assert summary == {
        "members": 18,
        "active": 18,
        "namespaced": {"app-bots": 4, "domain-experts": 13},
        "physical_packages": 35,
        "complete_identity_packs": 18,
        "cards": 18,
        "roster_rows": 18,
        "orphans": 6,
        "exclusions": 1,
    }


@pytest.fixture
def contract_copy(tmp_path):
    return copy_contract_tree(
        originforce_root(), tmp_path / "OriginForce-contract-copy"
    )


def test_mutated_snapshot_total_fails(contract_copy):
    schema_path = contract_copy / "docs" / "team-schema.yaml"
    schema = yaml.safe_load(schema_path.read_text(encoding="utf-8"))
    snapshot = schema["brand_teams"]["brand:originforce"]["snapshot"]
    snapshot["total"] += 1
    schema_path.write_text(
        yaml.safe_dump(schema, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )

    with pytest.raises(AssertionError, match="snapshot.total"):
        assert_snapshot_invariants(contract_copy)


def test_moved_namespace_meta_directory_fails(contract_copy, tmp_path):
    seat = contract_copy / "agents" / "app-bots" / "mbti"
    assert (seat / "META.json").is_file()
    shutil.move(str(seat), str(tmp_path / "moved-mbti-seat"))

    with pytest.raises(AssertionError, match="app-bots"):
        assert_snapshot_invariants(contract_copy)
