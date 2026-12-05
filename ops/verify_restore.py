"""Restore an actual Compose backup into a separately initialized PostgreSQL."""
import argparse
import os
import subprocess
import time
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("dump", type=Path)
p.add_argument("database", help="Name of a new empty database on the independent cluster")
p.add_argument("--source-project", required=True)
args = p.parse_args()
if not args.database.startswith("srs2_restore_"):
    raise SystemExit("Use a new database whose name starts with srs2_restore_.")
if not all(os.environ.get(key) for key in ("PGHOST", "PGPORT", "PGUSER")):
    raise SystemExit("Set PGHOST, PGPORT and PGUSER for the independent PostgreSQL.")

CHECK = """
SELECT 'Article', count(*), md5(string_agg(md5(row_to_json(a)::text), '' ORDER BY id)) FROM articles_article a
UNION ALL
SELECT 'Match', count(*), md5(string_agg(md5(row_to_json(m)::text), '' ORDER BY id)) FROM tournaments_match m
UNION ALL
SELECT 'MatchResult', count(*), md5(string_agg(md5(row_to_json(r)::text), '' ORDER BY id)) FROM tournaments_matchresult r
UNION ALL SELECT 'Users', count(*), NULL FROM auth_user
UNION ALL SELECT 'Teams', count(*), NULL FROM teams_team
UNION ALL SELECT 'Comments', count(*), NULL FROM comments_comment;
"""
source = subprocess.check_output(["docker", "compose", "-p", args.source_project, "exec", "-T",
                                  "postgres", "psql", "-XAt", "-U", "arena", "-d", "arena", "-c", CHECK])
start = time.monotonic()
subprocess.run(["createdb", args.database], check=True)
subprocess.run(["pg_restore", "--exit-on-error", "--no-owner", "--no-acl", "-d", args.database, args.dump], check=True)
restored = subprocess.check_output(["psql", "-XAt", "-d", args.database, "-c", CHECK])
elapsed = time.monotonic() - start
if source != restored:
    raise SystemExit("Контрольные суммы источника и восстановленной БД отличаются.")
print(f"Дамп {args.dump.stat().st_size} байт. Новая база {args.database}, восстановление и сверка {elapsed:.3f} с.")
print(restored.decode().strip())
