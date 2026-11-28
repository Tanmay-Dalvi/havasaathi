import { expect, test } from "@playwright/test";

test.describe("HawaSaathi End-to-End Competition Journeys", () => {
  test("Journeys 1-8 & 10: Location, AQ, Routine, Indoor, Mobility, Impact, Community, Assistant, Keyboard", async ({
    page,
  }) => {
    // Journey 1: Open app -> select location -> view air quality
    await page.goto("/");
    await expect(page.getByRole("heading", { name: /Environmental Decision Overview/i })).toBeVisible();
    await expect(page.getByText(/AI Mode: (Gemini|Cloudflare Backup|Deterministic Local)/i)).toBeVisible();
    await expect(page.getByText(/Open-Meteo Air Quality API/i)).toBeVisible({ timeout: 15000 });

    // Search and switch location
    const searchInput = page.getByLabel(/Search city or locality/i);
    await searchInput.fill("Gurugram");
    await page.getByRole("button", { name: /Select/i }).first().click({ timeout: 15000 });
    await expect(page.getByText(/Preferred location updated/i)).toBeVisible({ timeout: 10000 });

    // Visit Air Quality detail page
    await page.getByRole("link", { name: "Air Quality" }).click();
    await expect(page.getByRole("heading", { name: /Air Quality & Clean-Air Window Intelligence/i })).toBeVisible();
    await expect(page.getByRole("table")).toBeVisible();

    // Journey 2: Daily Planner -> generate, edit, save routine
    await page.getByRole("link", { name: "Daily Planner" }).click();
    await page.getByRole("button", { name: /Generate Personalized Routine/i }).click();
    const titleEdit = page.getByLabel("Routine Title");
    await expect(titleEdit).toBeVisible({ timeout: 15000 });
    await titleEdit.fill("E2E Custom Family Plan");
    await page.getByRole("button", { name: /Save Routine/i }).click();
    await expect(page.getByText(/Routine saved to local database/i)).toBeVisible();

    // Journey 3: Indoor Air Advisor -> select budget & room
    await page.getByRole("link", { name: "Indoor Air" }).click();
    await page.getByLabel("Budget Filter", { exact: true }).selectOption("zero_cost");
    await page.getByRole("button", { name: "Kitchen" }).click();
    await expect(page.getByText(/Dedicated Kitchen Exhaust/i)).toBeVisible();

    // Journey 4: Smart Mobility comparison
    await page.getByRole("link", { name: "Smart Mobility" }).click();
    await page.getByLabel(/Distance \(km\)/i).fill("12");
    await page.getByRole("button", { name: /Compare Modes/i }).click();
    await expect(page.getByRole("heading", { name: "Metro / Urban Rail" })).toBeVisible();

    // Journey 5: Personal Impact Tracker -> record activity & verify summary
    await page.getByRole("link", { name: "My Impact" }).click();
    await page.getByLabel("Notes (Optional)").fill("E2E Metro Commute");
    await page.getByRole("button", { name: /Record Activity/i }).click();
    await expect(page.getByText("E2E Metro Commute")).toBeVisible();

    // Community Action Center
    await page.getByRole("link", { name: "Community", exact: true }).click();
    await page.getByLabel("Action Note").fill("E2E Carpool Participation");
    await page.getByRole("button", { name: /Submit Collective Action/i }).click();
    await expect(page.getByText(/Action recorded under/i)).toBeVisible();

    // Journey 6 & 7: AI Assistant (live AI or deterministic mode)
    await page.getByRole("link", { name: "AI Assistant", exact: true }).click();
    await page.getByLabel("Ask a clean-air question").fill("How can I improve bedroom air quality cheaply?");
    await page.getByRole("button", { name: "Send" }).click();
    await expect(page.getByText(/Intelligence Mode: (gemini|cloudflare|deterministic)/i)).toBeVisible({ timeout: 25000 });

    // Settings & AI provider diagnostics
    await page.getByRole("link", { name: "Settings", exact: true }).click();
    await expect(page.getByRole("heading", { name: /Settings, Location & AI Diagnostics/i })).toBeVisible();

    // Journey 10: Keyboard navigation & skip link
    await page.keyboard.press("Tab");
    await expect(page.getByText("Skip to main content")).toBeVisible();
  });

  test("Journey 9: Mobile viewport responsiveness", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto("/");
    await expect(page.getByRole("button", { name: /Open navigation menu/i })).toBeVisible();
    await page.getByRole("button", { name: /Open navigation menu/i }).click();
    await expect(page.getByRole("link", { name: "Smart Mobility" })).toBeVisible();
  });

  test("Journey 8: Environmental API failure simulation renders honest fallback", async ({ page }) => {
    await page.route(
      (url) => url.pathname === "/api/v1/air-quality",
      (route) =>
        route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({
            location_name: "TestCity",
            country_code: "IN",
            latitude: 28.61,
            longitude: 77.21,
            primary_aqi: null,
            primary_aqi_label: "Unavailable",
            primary_aqi_scale: "unavailable",
            us_aqi: null,
            european_aqi: null,
            cpcb_indicative_aqi: null,
            cpcb_status_note: "External air-quality provider unreachable.",
            severity: "unavailable",
            dominant_pollutant: null,
            pollutants: [],
            weather: { temperature_c: null, relative_humidity_pct: null, wind_speed_kmh: null, dispersion_note: "Unavailable" },
            recommendations: ["Live air-quality telemetry is currently unreachable."],
            safety_advisory: "Data unavailable.",
            provenance: {
              source_name: "Open-Meteo Air Quality API (unreachable)",
              source_type: "unavailable",
              scale: "none",
              observation_timestamp: null,
              fetched_at: "2026-11-28T06:00:00Z",
              is_stale: true,
              freshness_label: "Unavailable — live API unreachable",
              methodology: "No fabricated values.",
              limitations: "API unreachable.",
            },
          }),
        })
    );
    await page.goto("/");
    await expect(page.getByText(/Unavailable — live API unreachable/i)).toBeVisible({ timeout: 10000 });
  });
});
