# PROGRESS.md — Topshirish (Handoff) Jurnali

Har bir agent vazifa tugaganda (yoki `blocked` / `review` ga o'tganda) jadvalning oxiriga yangi qator qo'shadi.

| Sana | Agent | Vazifa ID | Nima qilindi | Qaysi fayllarga tegildi | Nima qoldi | Keyingi agent bilishi kerak bo'lgan narsa |
|---|---|---|---|---|---|---|
| 2026-12-22 | Architect (rejalashtiruvchi) | — | Boshqaruv fayllari yaratildi. `marketplace_django_loyiha.md` va `oferta_maxfiylik_va_admin_prompt.md` asosida egalik jadvali, shartnomalar, vazifalar va ochiq savollar hujjatlashtirildi. | `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `PROJECT.md`, `TASKS.md`, `PROGRESS.md` | 0-bosqichdagi `T-010`–`T-012` va parallel `Agent-Legal` / `Agent-Admin` / `Agent-Partner` / `Agent-Review` vazifalari. | **Ziddiyatlar hal qilindi:** (1) `PLAN.md` loyiha ildizida yo'q, manba `/home/ozod/Загрузки/marketplace_django_loyiha.md` da — `T-010` da ko'chiriladi. (2) `PLAN.md` dagi `apps/dashboard` v1 da allaqachon bor, `apps/backoffice` esa 1-bosqichda yaratildi — ikkalasi `Agent-Admin` ga berildi. (3) `apps/partners` modellar/servislari `Agent-Core` da qoldi, `partner.` UI esa `Agent-Partner` (`apps/partners_portal`) ga ajratildi. (4) `CASHBACK_HOLD_DAYS`: kod/PLAN = 7 kun, yangi oferta qoralamasi = 10 kun (`TASKS.md` Ochiq savol #1). |
