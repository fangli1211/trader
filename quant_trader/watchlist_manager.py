#!/usr/bin/env python3
"""
自选股池管理 (Watchlist Manager)
- add / remove / list / clear
- 按 group 分组
- 与 morning_picker 配合：可只从 watchlist 中选股
"""
import sys, os, json, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from datetime import datetime
from core.database import SessionLocal
from core.models import Watchlist

USER_ID = 1

GROUPS = ['default', 'value', 'growth', 'dividend']


def add(code, name='', group='default', note=''):
    db = SessionLocal()
    try:
        existing = db.query(Watchlist).filter_by(
            user_id=USER_ID, stock_code=code, group=group
        ).first()
        if existing:
            print(f"⚠️ 已存在: {code} ({group})")
            return existing
        w = Watchlist(
            user_id=USER_ID, stock_code=code, stock_name=name,
            group=group, note=note, added_at=datetime.now()
        )
        db.add(w)
        db.commit()
        print(f"✅ 添加: {code} {name} -> {group}")
        return w
    finally:
        db.close()


def remove(code, group='default'):
    db = SessionLocal()
    try:
        n = db.query(Watchlist).filter_by(
            user_id=USER_ID, stock_code=code, group=group
        ).delete()
        db.commit()
        print(f"🗑️ 删除: {code} ({group}) - {n} 条")
    finally:
        db.close()


def list_group(group=None):
    db = SessionLocal()
    try:
        q = db.query(Watchlist).filter_by(user_id=USER_ID)
        if group:
            q = q.filter_by(group=group)
        items = q.order_by(Watchlist.added_at.desc()).all()
        return [{
            'code': w.stock_code, 'name': w.stock_name or '',
            'group': w.group, 'note': w.note or '',
            'added_at': w.added_at.strftime('%Y-%m-%d %H:%M') if w.added_at else '',
        } for w in items]
    finally:
        db.close()


def clear():
    db = SessionLocal()
    try:
        n = db.query(Watchlist).filter_by(user_id=USER_ID).delete()
        db.commit()
        print(f"🗑️ 清空 watchlist: {n} 条")
    finally:
        db.close()


def export_json(path=None):
    """导出到 web/watchlist.json (前端用)"""
    if path is None:
        path = os.path.join(os.path.dirname(__file__), 'web', 'watchlist.json')
    items = list_group()
    by_group = {}
    for item in items:
        by_group.setdefault(item['group'], []).append(item)
    out = {
        'as_of': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'total': len(items),
        'groups': {g: len(v) for g, v in by_group.items()},
        'by_group': by_group,
        'items': items,
    }
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"✅ 导出: {path} ({len(items)} 条)")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd')

    p_add = sub.add_parser('add', help='加股票')
    p_add.add_argument('code')
    p_add.add_argument('name', nargs='?', default='')
    p_add.add_argument('--group', default='default')
    p_add.add_argument('--note', default='')

    p_rm = sub.add_parser('remove', help='删股票')
    p_rm.add_argument('code')
    p_rm.add_argument('--group', default='default')

    p_ls = sub.add_parser('list', help='列出股票')
    p_ls.add_argument('--group', default=None)

    sub.add_parser('clear', help='清空')
    sub.add_parser('export', help='导出 JSON')

    args = ap.parse_args()
    if args.cmd == 'add':
        add(args.code, args.name, args.group, args.note)
    elif args.cmd == 'remove':
        remove(args.code, args.group)
    elif args.cmd == 'list':
        items = list_group(args.group)
        for i in items:
            print(f"  {i['code']} {i['name']:6s} [{i['group']:8s}] {i['note']}")
        if not items:
            print("  (空)")
    elif args.cmd == 'clear':
        clear()
    elif args.cmd == 'export':
        export_json()
    else:
        ap.print_help()


if __name__ == '__main__':
    main()
