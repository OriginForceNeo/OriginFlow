"""OriginForce 法规分片的跨仓契约测试。

self-contained CI 没有 OriginForce sibling 时跳过；full-chain 与本地双仓
环境会读取真实契约仓，禁止把无法解析的 YAML 当成文本台账继续维护。
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
import yaml

import schema_common as sc


def test_law_regulations_parse_with_120_unique_active_rules():
    originforce_root = Path(
        os.environ.get("ORIGINFORCE_ROOT", sc.ORIGINFORCE_ROOT)
    )
    law_dir = originforce_root / "law" / "regulations"
    if not law_dir.is_dir():
        pytest.skip(f"OriginForce sibling 不存在: {law_dir}")

    files = sorted(law_dir.glob("part*-chapter-axioms.yaml"))
    assert len(files) == 8

    records = []
    for path in files:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        assert isinstance(data, list), path.name
        assert len(data) == 15, path.name
        records.extend(data)

    ids = [record["id"] for record in records]
    assert len(records) == 120
    assert len(set(ids)) == 120
    assert all(record["level"] == "active" for record in records)
    assert all(isinstance(record["statement"], str) and record["statement"]
               for record in records)

    # 这些条目在修复前就是空 check，audit_note 明确登记“待补写”；
    # YAML 语法修复不得被误解为已经补齐执法规则。
    empty_checks = {
        record["id"] for record in records if not record.get("check")
    }
    assert empty_checks == {
        "LIC-D16-001", "LIC-D16-002", "LIC-D16-003",
        "LIC-F26-001", "LIC-F26-002", "LIC-F26-003",
        "LIC-G31-001", "LIC-G31-002", "LIC-G31-003",
    }
