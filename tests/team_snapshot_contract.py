"""snapshot 复算逻辑；输入为 OriginForce 契约仓目录，全程只读。"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import yaml

import schema_common as sc

IDENTITY_FILES = {
    "IDENTITY.md", "MEMORY.md", "TOOLS.md", "USER.md",
    "DAILY.md", "EVOLUTION.md", "META.json",
}
NAMESPACES = ("app-bots", "domain-experts")


def seat_packages(parent: Path) -> list[Path]:
    """末级席位包 = 直接包含 META.json 的子目录。"""
    if not parent.is_dir():
        return []
    return sorted(
        path for path in parent.iterdir()
        if path.is_dir() and (path / "META.json").is_file()
    )


def assert_snapshot_invariants(root: Path) -> dict:
    schema_path = root / "docs" / "team-schema.yaml"
    schema = yaml.safe_load(schema_path.read_text(encoding="utf-8"))
    team = schema["brand_teams"]["brand:originforce"]
    snapshot = team["snapshot"]
    members = sc.members_of(schema)
    member_ids = [member["agent_id"] for member in members]
    expected_ids = set(member_ids)

    assert len(member_ids) == len(expected_ids), "members[].agent_id 重复"
    assert snapshot["total"] == len(members), "snapshot.total != members[]"
    active = sum(member.get("status") == "active" for member in members)
    assert snapshot["active_count"] == active, "snapshot.active_count 不一致"
    levels = Counter(member["level"] for member in members)
    assert snapshot["by_level"] == dict(levels), "snapshot.by_level 不一致"
    assert snapshot["orphans_count"] == len(team.get("orphans", [])), \
        "snapshot.orphans_count 不一致"
    assert snapshot["non_member_exclusions_count"] == len(
        team.get("non_member_exclusions", [])
    ), "snapshot.non_member_exclusions_count 不一致"

    agents = root / "agents"
    top_packs = seat_packages(agents)
    top_ids = {path.name for path in top_packs}
    assert top_ids == expected_ids, (
        f"顶层 META 席位与 members[] 不一致: "
        f"only_dirs={sorted(top_ids - expected_ids)}, "
        f"only_members={sorted(expected_ids - top_ids)}"
    )
    complete = sum(
        IDENTITY_FILES <= {path.name for path in package.iterdir()
                           if path.is_file()}
        for package in top_packs
    )
    assert snapshot["core_identity_packs_complete"] == complete, \
        "core_identity_packs_complete 不一致"

    namespace_counts = {name: len(seat_packages(agents / name))
                        for name in NAMESPACES}
    namespaced = snapshot["namespaced_seats"]
    for name, count in namespace_counts.items():
        assert namespaced[name] == count, f"namespaced_seats.{name} 不一致"
    namespaced_total = sum(namespace_counts.values())
    assert namespaced["total"] == namespaced_total, \
        "namespaced_seats.total 不一致"
    assert snapshot["physical_seat_packages_count"] == (
        len(top_packs) + namespaced_total
    ), "physical_seat_packages_count 不一致"

    generated = root / "docs" / "generated"
    card_paths = sorted((generated / "agent-cards").glob("*.json"))
    card_ids = {path.stem for path in card_paths}
    assert len(card_paths) == len(card_ids), "agent card 文件名重复"
    assert card_ids == expected_ids, (
        f"卡片与 members[] 不一致: only_cards={sorted(card_ids - expected_ids)}, "
        f"missing_cards={sorted(expected_ids - card_ids)}"
    )
    assert snapshot["generated_agent_cards_count"] == len(card_paths), \
        "generated_agent_cards_count 不一致"

    expected_hash = sc.schema_content_hash(schema)
    bindings = sc.binding_by_id(schema)
    for member in members:
        agent_id = member["agent_id"]
        path = generated / "agent-cards" / f"{agent_id}.json"
        card = json.loads(path.read_text(encoding="utf-8"))
        expected_card = sc.render_agent_card(
            member, bindings[agent_id], expected_hash
        )
        assert card == expected_card, f"卡片内容与 schema 渲染不一致: {path.name}"

    roster = json.loads((generated / "feishu-roster.json").read_text(
        encoding="utf-8"
    ))
    rows = roster["roster"]
    row_ids = [row["agent_id"] for row in rows]
    assert len(row_ids) == len(set(row_ids)), "roster agent_id 重复"
    assert set(row_ids) == expected_ids, "roster 与 members[] ID 集合不一致"
    assert roster == sc.render_feishu_roster(schema), \
        "feishu-roster 内容与 schema 渲染不一致"

    return {
        "members": len(members),
        "active": active,
        "namespaced": namespace_counts,
        "physical_packages": len(top_packs) + namespaced_total,
        "complete_identity_packs": complete,
        "cards": len(card_paths),
        "roster_rows": len(rows),
        "orphans": len(team.get("orphans", [])),
        "exclusions": len(team.get("non_member_exclusions", [])),
    }
