# ParkShare visual design

The redesign combines **Urban Mint** (default light), **Midnight Drive** (optional dark), and Electric Mobility-inspired gradient accents and motion. The chosen palette is applied throughout the same React application; themes do not change access permissions, available bays, calculated prices or payment rules.

- Use **Dark/Light** on the sign-in screen or workspace header to switch. The preference is stored in the browser under `parkshare-appearance` and persists across navigation, demo-role changes and reloads. Storage failures fall back to an in-memory preference.
- The sign-in route remains the default startup for the Windows demo. Click **Explore ParkShare** to visit the public introduction at `/#/welcome`.
- Dashboard counters use returned data (not promotional statistics), charts use the existing analytics endpoint; animation is cosmetic. Reduced-motion preference disables decorative motion and animated counters.
- Parking images are AI-generated, representative illustrations for covered and open bays, not photographs of specific listings. They use local WebP assets, captioned as illustrations. No external image host is required.
- OpenStreetMap tiles load automatically for the visible parking map, with attribution and a retry control after errors. The map sends the viewed geographic area to the provider; approximate parking pins and radius are distinct from private coordinates. No tiles are loaded in the offline HTML preview. Revenue distribution uses the actual net ledger totals with green owner share and amber platform commission, labeled with amounts and percentages.
- Both the production-format bundle and the offline preview are generated from the same source. The preview builder inlines WebP assets to make its HTML self-contained. The preview remains synthetic/local simulation, not a substitute for the backend or Razorpay Test Mode.

## Screenshots (fresh seeded development demo)

### Sign in

![Urban Mint sign-in](previews/urban-login-light.webp)

### Public landing

![ParkShare landing](previews/urban-welcome-light.webp)

### Driver dashboard

![Urban Mint dashboard](previews/urban-dashboard-light.webp)

### Parking search — light

![Urban Mint parking search](previews/urban-discover-light.webp)

### Parking search — dark

![Midnight Drive parking search](previews/urban-discover-dark.webp)

### Owner analytics — dark

![Midnight Drive analytics](previews/urban-analytics-dark.webp)

## Verification

For browser-based checks against a freshly seeded local development demo:

```sh
# Set CHROMIUM to your installed Chromium executable if needed.
# Install Playwright in your testing environment.
python e2e/test_design_browser.py
python e2e/test_browser.py
python e2e/test_checkout_browser.py
python e2e/test_gateway_browser.py
python preview/test_preview.py
```

The design test checks default appearance, persistence through a reload and a role switch, navigation, image loading, narrow viewport overflow, dark checkout and reduced motion. The gateway test uses a mocked provider; a real Razorpay sandbox transaction requires the account holder's own test credentials.
