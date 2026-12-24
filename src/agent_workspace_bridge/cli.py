# Created by 11Hopem
# Copyright (c) 2026 11Hopem. All rights reserved.
# Licensed under 11Hopem Proprietary License.

"""
Command-line interface for the Agent Workspace Bridge.
"""

import sys
import argparse
import logging
from pathlib import Path

from .config import BridgeConfig
from .bridge import WorkspaceBridge
from .sidebar import Sidebar
from .renamer import rename_all
from .watcher import WorkspaceWatcher


def cmd_doctor(config: BridgeConfig) -> int:
    """Audit project registration coverage across Antigravity, Claude Code, Cursor, and Cline."""
    print("=" * 65)
    print("Agent Workspace Bridge — System Doctor")
    print("Created by 11Hopem (https://11hopem.com)")
    print("=" * 65)

    bridge = WorkspaceBridge(config)
    dups_removed = bridge.deduplicate_antigravity_projects()
    if dups_removed > 0:
        print(f"\n✓ Automatically cleaned {dups_removed} duplicate project configurations in Antigravity.")

    projects = bridge.discover_projects()
    registered_uris = bridge.get_registered_antigravity_uris()
    claude_app_paths = bridge.get_claude_app_session_paths()

    print(f"\nDiscovered Personal Projects ({len(projects)} total):")
    missing_antigravity = []
    missing_claude = []
    missing_claude_app = []

    for p in projects:
        is_in_ag = bridge.is_registered_in_antigravity(p, registered_uris)
        encoded_name = str(p.resolve()).replace("/", "-")
        claude_mem = (config.claude_projects_dir / encoded_name / "memory").exists()

        if not is_in_ag:
            missing_antigravity.append(p.name)
        if not claude_mem:
            missing_claude.append(p.name)
        if str(p.resolve()) not in claude_app_paths:
            missing_claude_app.append(p.name)

    print(f"  ✓ Antigravity Registered: {len(projects) - len(missing_antigravity)} / {len(projects)}")
    if missing_antigravity:
        print(f"    ↳ Pending Antigravity registration ({len(missing_antigravity)}): {missing_antigravity}")

    agy_status = "Installed" if config.agy_binary.exists() else "Missing"
    print(f"  ✓ Antigravity CLI (agy): {agy_status} ({config.agy_binary})")

    print(f"  ✓ Claude Code Registered: {len(projects) - len(missing_claude)} / {len(projects)}")
    if missing_claude:
        print(f"    ↳ Pending Claude memory workspace ({len(missing_claude)}): {missing_claude}")

    # The app cannot be populated from here: a session must be opened from Claude itself.
    print(f"  ✓ Claude App Sessions: {len(projects) - len(missing_claude_app)} / {len(projects)}")
    if missing_claude_app:
        print(f"    ↳ No Claude app session yet ({len(missing_claude_app)}): {missing_claude_app}")
        print("      Ask Claude to sync them: one top-level session per project, 'Job' group.")

    company_projects = bridge.discover_company_projects()
    if company_projects:
        print(f"\nDiscovered Company Projects ({len(company_projects)} total in intetra):")
        comp_missing_ag = []
        comp_missing_claude = []

        for cp in company_projects:
            is_in_ag = bridge.is_registered_in_antigravity(cp, registered_uris)
            encoded_name = str(cp.resolve()).replace("/", "-")
            claude_mem = (config.claude_projects_dir / encoded_name / "memory").exists()

            if not is_in_ag:
                comp_missing_ag.append(cp.name)
            if not claude_mem:
                comp_missing_claude.append(cp.name)

        print(f"  ✓ Antigravity Registered: {len(company_projects) - len(comp_missing_ag)} / {len(company_projects)}")
        if comp_missing_ag:
            print(f"    ↳ Pending Antigravity registration: {comp_missing_ag}")
        print(f"  ✓ Claude Code Registered: {len(company_projects) - len(comp_missing_claude)} / {len(company_projects)}")
        if comp_missing_claude:
            print(f"    ↳ Pending Claude memory workspace: {comp_missing_claude}")

    print("\n" + "=" * 65)
    return 0


def cmd_sync(config: BridgeConfig) -> int:
    """Synchronize all projects across all AI tools."""
    print("Starting autonomous multi-AI workspace synchronization...")
    bridge = WorkspaceBridge(config)
    summary = bridge.sync_all()

    print(f"\nScan Summary:")
    print(f"  • Total projects scanned: {summary.total_projects}")
    print(f"  • Duplicate Antigravity entries cleaned: {summary.duplicates_removed}")
    print(f"  • New Antigravity IDE projects registered: {summary.antigravity_synced}")
    print(f"  • New Antigravity projects promoted to top via prompt: {summary.antigravity_bootstrapped}")
    print(f"  • New Claude Code project workspaces initialized: {summary.claude_synced}")
    print(f"  • New Cursor rule links configured: {summary.cursor_synced}")
    print(f"  • New Cline rule links configured: {summary.cline_synced}")
    print(f"  • Rule 4 Blueprint files verified/repaired: {summary.blueprints_repaired}")

    if summary.errors:
        print("\nErrors encountered:")
        for err in summary.errors:
            print(f"  ✗ {err}")
        return 1

    print("\n✓ All AI workspaces are 100% reconciled and synchronized.")
    return 0


def cmd_sidebar(config: BridgeConfig) -> int:
    """Show how the two sidebars differ from the project index notes."""
    sidebar = Sidebar(config)
    wanted = sidebar.wanted()
    print(f"Project index: {len(wanted)} chats")
    differences = sidebar.differences(wanted)
    for app, lines in differences.items():
        print(f"{'✗' if lines else '✓'} {app}: {len(lines)} difference(s)")
        for line in lines:
            print(f"    {line}")
    return 1 if any(differences.values()) else 0


def cmd_watch(config: BridgeConfig, interval: float) -> int:
    """Run foreground directory watcher."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    watcher = WorkspaceWatcher(config, poll_interval=interval)
    watcher.run_forever()
    return 0


def cmd_bump(config: BridgeConfig, target: str) -> int:
    """Register and send an initial prompt to promote a personal project to the top of Antigravity."""
    bridge = WorkspaceBridge(config)
    candidate = Path(target).expanduser()
    if not candidate.exists():
        candidate = config.workspace_root / target

    if not candidate.exists() or not candidate.is_dir():
        print(f"✗ Target project directory not found: {target}")
        return 1

    if not config.is_safe_project_path(candidate):
        print(f"✗ Rejected by Rule 1 isolation boundary: {candidate}")
        return 1

    registered_uris = bridge.get_registered_antigravity_uris()
    bridge.sync_project_to_antigravity(candidate, registered_uris)
    bridge.sync_project_to_claude(candidate)
    bridge.sync_project_to_cursor(candidate)
    bridge.sync_project_to_cline(candidate)
    bridge.ensure_blueprint_files(candidate)

    ok = bridge.bootstrap_antigravity_project(candidate, registered_uris=registered_uris, force=True)
    if ok:
        print(f"✓ Project '{candidate.name}' promoted to the top of Antigravity via initial prompt.")
        return 0

    print(f"✗ Could not send bootstrap prompt for '{candidate.name}' (verify agy CLI at {config.agy_binary}).")
    return 1


def cmd_rename(config: BridgeConfig, apply: bool) -> int:
    """Apply the names in ai-context/project-names.json to every tool and Markdown file."""
    report = rename_all(config, apply=apply)
    print("\n".join(report) or "✓ Every name is up to date.")
    if report and not apply:
        print(f"\n{len(report)} changes listed, nothing written. Add --apply to write them.")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="agent-workspace-bridge",
        description="Autonomous Multi-AI Project & Workspace Synchronizer (11Hopem)",
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    subparsers.add_parser("doctor", help="Check workspace registration coverage across AI tools")
    subparsers.add_parser("sync", help="Synchronize all projects across Antigravity, Claude, Cursor, and Cline")

    subparsers.add_parser("sidebar", help="Compare both sidebars with the project index notes")

    bump_parser = subparsers.add_parser("bump", help="Promote a personal project to the top of Antigravity sidebar")
    bump_parser.add_argument("project", help="Project name under ~/Job or path")

    rename_parser = subparsers.add_parser("rename", help="Apply the project names in ai-context/project-names.json")
    rename_parser.add_argument("--apply", action="store_true", help="Write the changes instead of listing them")

    watch_parser = subparsers.add_parser("watch", help="Watch workspace directory and sync new projects instantly")
    watch_parser.add_argument("--interval", type=float, default=2.0, help="Polling interval in seconds")

    args = parser.parse_args(argv)
    config = BridgeConfig()

    if args.command == "doctor":
        return cmd_doctor(config)
    elif args.command == "sync":
        return cmd_sync(config)
    elif args.command == "sidebar":
        return cmd_sidebar(config)
    elif args.command == "bump":
        return cmd_bump(config, args.project)
    elif args.command == "rename":
        return cmd_rename(config, args.apply)
    elif args.command == "watch":
        return cmd_watch(config, args.interval)
    else:
        parser.print_help()
        return 0


if __name__ == "__main__":
    sys.exit(main())
