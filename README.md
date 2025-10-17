# Broccoli Bot with Story — Instagram carousel + Story (Kaufland, Lidl, Albert, Penny, Tesco)

Tento repozitář zveřejňuje denně carousel post (5 obrázků) a následně **story** s vítězným obchodem.
Datum generování: 17. 10. 2025 20:16

## Změny oproti základní verzi
- Po publikaci carouselu bot vytvoří Story se stejným obrázkem (první snímek) a textem:
  "🥦 Nejlevnější brokolici dnes najdeš v <obchod> — <cena>! Podívej se na dnešní srovnání 👇"
- Používáme oficiální Instagram Graph API (is_story=true) pro publikaci story.
- Pokud logo z Wikipedie není dostupné nebo nevyhovuje licenčním podmínkám, použije se textový název obchodu.

## Co je v ZIPu
- `post_broccoli.py` — hlavní skript (carousel + story)
- `requirements.txt`
- `.github/workflows/daily_post.yml`
- `README.md` (tento soubor)

## Nasazení (shrnutí)
1. Nahraj obsah ZIP do GitHub repozitáře.
2. V GitHub → Settings → Secrets přidej `PAGE_ACCESS_TOKEN`, `IG_USER_ID`, `GITHUB_TOKEN` (volitelné), a volitelné `URL_*` proměnné pro přesné produktové stránky.
3. Workflow poběží denně v 08:00 CET a zveřejní carousel a story.

## Poznámky o story a omezeních
- Story publikované přes Graph API jsou jednoduché obrázky (nelze přidat samolepky, hudbu, odkaz apod.).
- Story publikovaná automaticky budou mít stejný obrázek jako první snímek carouselu.
- Pokud chceš v budoucnu přidat textové nálepky, gify nebo další úpravy, je potřeba použít neoficiální knihovny (riziko zablokování účtu). Doporučuji držet se oficiální cesty.

## Test lokálně
Viz původní README. Doporučuji nejprve spustit lokálně a zkontrolovat výstup (uložené obrázky a caption), poté zapnout Actions.
