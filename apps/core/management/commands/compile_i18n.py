"""Sof Python (stdlib) yordamida GNU gettext .po fayllarini .mo ga kompilyatsiya qilish.

Tizimda `msgfmt` (gettext) o'rnatilmagan muhitlarda ham `locale/<til>/LC_MESSAGES/django.mo`
fayllarini yaratish va tekshirish uchun ishlatiladi. Agar `gettext` o'rnatilgan bo'lsa,
oddiy `python manage.py compilemessages` ham ayni shu .po fayllar bilan ishlaydi.
"""

from __future__ import annotations

import array
import ast
import gettext
import io
import re
import struct
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.template.base import Lexer, TokenType

# Placeholder tekshiruvi: %(name)s, %s, %d kabi format belgilari
_PLACEHOLDER_RE = re.compile(r"%\([a-zA-Z0-9_]+\)[#0\- +]*\d*(?:\.\d+)?[diouxXeEfFgGcrs]|%%|%[sdif]")

# Python fayllarda izlanadigan gettext funksiya nomlari
_GETTEXT_FUNCS = {"_", "gettext", "gettext_lazy", "ugettext", "ugettext_lazy"}
_TRANS_TAG_RE = re.compile(r"^(?:trans|translate)\s+(['\"])((?:\\.|(?!\1).)*)\1(?:\s|$)")


def _unescape_po(raw: str) -> str:
    """PO fayldagi qo'shtirnoq ichidagi qatorni Python matniga aylantiradi."""
    try:
        return ast.literal_eval(f'"{raw}"')
    except SyntaxError:
        return (
            raw.replace(r"\\", "\x00")
            .replace(r"\n", "\n")
            .replace(r"\r", "\r")
            .replace(r"\t", "\t")
            .replace(r'\"', '"')
            .replace("\x00", "\\")
        )


def parse_po(po_path: Path) -> tuple[dict[tuple[str | None, str], str | dict[int, str]], list[str]]:
    """GNU .po faylini o'qiydi va {(msgctxt, msgid): msgstr} lug'atini qaytaradi."""
    text = po_path.read_text(encoding="utf-8-sig")
    entries: dict[tuple[str | None, str], str | dict[int, str]] = {}
    warnings: list[str] = []

    msgctxt: str | None = None
    msgid: str | None = None
    msgid_plural: str | None = None
    msgstr: str | None = None
    msgstr_plural: dict[int, str] = {}
    current_field: tuple[str, int | None] | None = None
    flags: set[str] = set()

    def flush():
        nonlocal msgctxt, msgid, msgid_plural, msgstr, msgstr_plural, current_field, flags
        if msgid is None:
            msgctxt = None
            flags = set()
            current_field = None
            return
        is_fuzzy = "fuzzy" in flags and msgid != ""
        key_id = msgid if msgid_plural is None else f"{msgid}\x00{msgid_plural}"
        key = (msgctxt, key_id)

        if msgid_plural is not None:
            if is_fuzzy:
                warnings.append(f"Fuzzy yozuv o'tkazib yuborildi: {msgid[:50]!r}")
            elif msgstr_plural and any(v for v in msgstr_plural.values()):
                entries[key] = dict(msgstr_plural)
        else:
            val = msgstr or ""
            if is_fuzzy:
                warnings.append(f"Fuzzy yozuv o'tkazib yuborildi: {msgid[:50]!r}")
            elif msgid == "" or val != "":
                entries[key] = val

        msgctxt = None
        msgid = None
        msgid_plural = None
        msgstr = None
        msgstr_plural = {}
        current_field = None
        flags = set()

    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            flush()
            continue
        if line.startswith("#,"):
            flags.update(part.strip() for part in line[2:].split(","))
            continue
        if line.startswith("#"):
            continue

        if line.startswith("msgctxt "):
            if msgid is not None:
                flush()
            m = re.match(r'^msgctxt\s+"(.*)"$', line)
            if not m:
                raise CommandError(f"{po_path}:{line_no}: msgctxt sintaksis xatosi")
            msgctxt = _unescape_po(m.group(1))
            current_field = ("msgctxt", None)
        elif line.startswith("msgid_plural "):
            m = re.match(r'^msgid_plural\s+"(.*)"$', line)
            if not m:
                raise CommandError(f"{po_path}:{line_no}: msgid_plural sintaksis xatosi")
            msgid_plural = _unescape_po(m.group(1))
            current_field = ("msgid_plural", None)
        elif line.startswith("msgid "):
            if msgid is not None:
                flush()
            m = re.match(r'^msgid\s+"(.*)"$', line)
            if not m:
                raise CommandError(f"{po_path}:{line_no}: msgid sintaksis xatosi")
            msgid = _unescape_po(m.group(1))
            current_field = ("msgid", None)
        elif line.startswith("msgstr["):
            m = re.match(r'^msgstr\[(\d+)\]\s+"(.*)"$', line)
            if not m:
                raise CommandError(f"{po_path}:{line_no}: msgstr[n] sintaksis xatosi")
            idx = int(m.group(1))
            msgstr_plural[idx] = _unescape_po(m.group(2))
            current_field = ("msgstr_plural", idx)
        elif line.startswith("msgstr "):
            m = re.match(r'^msgstr\s+"(.*)"$', line)
            if not m:
                raise CommandError(f"{po_path}:{line_no}: msgstr sintaksis xatosi")
            msgstr = _unescape_po(m.group(1))
            current_field = ("msgstr", None)
        elif line.startswith('"') and line.endswith('"') and current_field is not None:
            chunk = _unescape_po(line[1:-1])
            field_name, idx = current_field
            if field_name == "msgctxt":
                msgctxt = (msgctxt or "") + chunk
            elif field_name == "msgid":
                msgid = (msgid or "") + chunk
            elif field_name == "msgid_plural":
                msgid_plural = (msgid_plural or "") + chunk
            elif field_name == "msgstr":
                msgstr = (msgstr or "") + chunk
            elif field_name == "msgstr_plural" and idx is not None:
                msgstr_plural[idx] = msgstr_plural.get(idx, "") + chunk
        else:
            raise CommandError(f"{po_path}:{line_no}: tushunarsiz qator: {line}")

    flush()
    return entries, warnings


def build_mo_bytes(entries: dict[tuple[str | None, str], str | dict[int, str]]) -> bytes:
    """GNU gettext little-endian binary .mo fayl baytlarini quradi."""
    catalog: dict[bytes, bytes] = {}
    for (ctx, key_id), val in entries.items():
        if ctx is not None:
            src_bytes = f"{ctx}\x04{key_id}".encode("utf-8")
        else:
            src_bytes = key_id.encode("utf-8")

        if isinstance(val, dict):
            max_idx = max(val.keys())
            dst_bytes = "\x00".join(val.get(i, "") for i in range(max_idx + 1)).encode("utf-8")
        else:
            dst_bytes = val.encode("utf-8")
        catalog[src_bytes] = dst_bytes

    # GNU gettext qidiruvi uchun kalitlar bayt tartibida saralanishi shart
    keys = sorted(catalog.keys())
    offsets: list[tuple[int, int, int, int]] = []
    ids = b""
    strs = b""
    for k in keys:
        v = catalog[k]
        offsets.append((len(ids), len(k), len(strs), len(v)))
        ids += k + b"\x00"
        strs += v + b"\x00"

    n = len(keys)
    keystart = 7 * 4 + 16 * n
    valuestart = keystart + len(ids)
    koffsets: list[int] = []
    voffsets: list[int] = []
    for o1, l1, o2, l2 in offsets:
        koffsets.extend([l1, o1 + keystart])
        voffsets.extend([l2, o2 + valuestart])

    header = struct.pack(
        "Iiiiiii",
        0x950412DE,  # GNU MO magic number (little-endian)
        0,           # format version
        n,           # number of strings
        7 * 4,       # offset of original strings table
        7 * 4 + 8 * n,  # offset of translated strings table
        0,           # hashing table size
        0,           # hashing table offset
    )
    return header + array.array("i", koffsets + voffsets).tobytes() + ids + strs


def validate_placeholders(entries: dict[tuple[str | None, str], str | dict[int, str]], po_path: Path) -> list[str]:
    """Manba va tarjima matnidagi %(nom)s kabi format belgilar mosligini tekshiradi."""
    errors: list[str] = []
    for (ctx, key_id), val in entries.items():
        if key_id == "":
            continue
        src_parts = key_id.split("\x00")
        expected = {m for m in _PLACEHOLDER_RE.findall(src_parts[0]) if m != "%%"}
        targets = val.values() if isinstance(val, dict) else [val]
        for idx, t in enumerate(targets):
            if not t:
                continue
            found = {m for m in _PLACEHOLDER_RE.findall(t) if m != "%%"}
            if expected != found:
                errors.append(
                    f"{po_path}: placeholder mos emas [{key_id[:45]!r}] -> kutilgan {sorted(expected)}, topilgan {sorted(found)}"
                )
    return errors


def _extract_source_keys(base_dir: Path) -> set[str]:
    """Shablonlar (Django Lexer) va Python fayllardagi (AST) barcha tarjima kalitlarini yig'adi."""
    keys: set[str] = set()

    # 1. HTML shablonlardan {% trans %} va {% blocktrans %} kalitlarini ajratish
    for tpl in (base_dir / "templates").rglob("*.html"):
        text = tpl.read_text(encoding="utf-8")
        tokens = Lexer(text).tokenize()
        i = 0
        while i < len(tokens):
            tok = tokens[i]
            if tok.token_type == TokenType.BLOCK:
                content = tok.contents.strip()
                m = _TRANS_TAG_RE.match(content)
                if m:
                    raw = m.group(2)
                    # Qochirilgan qo'shtirnoqlarni oddiy matnga aylantiramiz
                    keys.add(raw.replace(r"\'", "'").replace(r'\"', '"').replace(r"\\", "\\"))
                elif content.startswith("blocktrans ") or content in {"blocktrans", "blocktranslate"} or content.startswith("blocktranslate "):
                    parts: list[str] = []
                    i += 1
                    while i < len(tokens):
                        inner = tokens[i]
                        if inner.token_type == TokenType.BLOCK:
                            inner_name = inner.contents.strip().split()[0]
                            if inner_name in {"endblocktrans", "endblocktranslate"}:
                                break
                            if inner_name == "plural":
                                # Ko'plik qismi alohida saqlanishi mumkin
                                msg = "".join(parts)
                                if "trimmed" in content.split():
                                    msg = " ".join(msg.split())
                                if msg:
                                    keys.add(msg)
                                parts = []
                                i += 1
                                continue
                        elif inner.token_type == TokenType.TEXT:
                            parts.append(inner.contents)
                        elif inner.token_type == TokenType.VAR:
                            var_name = inner.contents.split("|")[0].strip()
                            parts.append(f"%({var_name})s")
                        i += 1
                    msg = "".join(parts)
                    if "trimmed" in content.split():
                        msg = " ".join(msg.split())
                    if msg:
                        keys.add(msg)
            i += 1

    # 2. Python fayllardan AST orqali gettext() / _() kalitlarini ajratish
    py_roots = [base_dir / "apps", base_dir / "config"]
    for root in py_roots:
        if not root.exists():
            continue
        for py_file in root.rglob("*.py"):
            if "migrations" in py_file.parts:
                continue
            try:
                tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and node.args:
                    func = node.func
                    func_name = func.id if isinstance(func, ast.Name) else (func.attr if isinstance(func, ast.Attribute) else None)
                    if func_name in _GETTEXT_FUNCS:
                        arg0 = node.args[0]
                        if isinstance(arg0, ast.Constant) and isinstance(arg0.value, str) and arg0.value:
                            keys.add(arg0.value)
    return keys


class Command(BaseCommand):
    help = "locale/*/LC_MESSAGES/django.po fayllarini sof Python orqali django.mo ga kompilyatsiya qiladi."

    def add_arguments(self, parser):
        parser.add_argument(
            "--locale",
            "-l",
            action="append",
            dest="locales",
            help="Faqat ko'rsatilgan til(lar)ni kompilyatsiya qilish (masalan: -l ru -l en).",
        )
        parser.add_argument(
            "--check",
            action="store_true",
            help="Fayllarni yozmasdan, placeholder mosligi va barcha kalitlar tarjima qilinganini tekshiradi.",
        )

    def handle(self, *args, **options):
        locale_dirs = getattr(settings, "LOCALE_PATHS", [])
        if not locale_dirs:
            raise CommandError("LOCALE_PATHS sozlanmagan.")

        base_dir = Path(settings.BASE_DIR)
        requested = set(options.get("locales") or [])
        check_only = bool(options.get("check"))
        source_keys = _extract_source_keys(base_dir) if check_only else set()

        total_compiled = 0
        all_errors: list[str] = []

        for loc_root in locale_dirs:
            root = Path(loc_root)
            if not root.exists():
                continue
            for po_path in sorted(root.glob("*/LC_MESSAGES/*.po")):
                lang = po_path.parent.parent.name
                if requested and lang not in requested:
                    continue

                entries, warnings = parse_po(po_path)
                for w in warnings:
                    self.stdout.write(self.style.WARNING(w))

                ph_errors = validate_placeholders(entries, po_path)
                all_errors.extend(ph_errors)

                mo_bytes = build_mo_bytes(entries)
                # Yaratilgan .mo fayl Python'ning rasmiy gettext parserida ochilishini tekshiramiz
                gettext.GNUTranslations(io.BytesIO(mo_bytes))

                if check_only:
                    defined = {k[1].split("\x00")[0] for k in entries.keys() if k[1] != ""}
                    missing = sorted(source_keys - defined)
                    if missing:
                        sample = ", ".join(repr(x[:40]) for x in missing[:8])
                        all_errors.append(
                            f"{po_path}: {len(missing)} ta tarjima qilinmagan kalit (namuna: {sample})"
                        )
                    self.stdout.write(
                        self.style.SUCCESS(f"[OK] {lang}: {len(defined)} ta tarjima tekshirildi ({po_path.name})")
                    )
                else:
                    mo_path = po_path.with_suffix(".mo")
                    mo_path.write_bytes(mo_bytes)
                    total_compiled += 1
                    self.stdout.write(
                        self.style.SUCCESS(
                            f"Kompilyatsiya qilindi: {mo_path.relative_to(base_dir)} ({len(entries) - 1} ta yozuv)"
                        )
                    )

        if all_errors:
            for err in all_errors:
                self.stderr.write(self.style.ERROR(err))
            raise CommandError(f"i18n tekshiruvida {len(all_errors)} ta xato topildi.")

        if not check_only and total_compiled == 0:
            raise CommandError("Kompilyatsiya qilish uchun .po fayllar topilmadi.")
