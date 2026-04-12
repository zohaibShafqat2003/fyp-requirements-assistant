// apps/ui/src/lib/triggerStitchGeneration.ts
// Shared helper used by both UIContractCard (single) and GenerateAllDialog (bulk).

import type { UIContract, BlueprintData, ScreenSpec } from "@/types/blueprint";

/**
 * Builds the enriched Stitch payload and fires the generate-screen API call.
 * Returns the job_id string on success, or null on failure.
 * Does NOT update the Zustand store — the caller is responsible for that.
 */
export async function triggerStitchGeneration(
  contract: UIContract,
  screenSpec: ScreenSpec | undefined,
  blueprintData: BlueprintData | undefined,
  projectName?: string,
  referenceImageUrl?: string,
  apiBase?: string
): Promise<string | null> {
  try {
    // ── Domain from run metadata (BlueprintData.meta.domain) ─────────────────
    const domain = blueprintData?.meta?.domain ?? "SaaS";

    // ── Real design tokens from UIUXPack ─────────────────────────────────────
    const designTokens = blueprintData?.uiuxPack?.design_tokens ?? {
      colors: ["#09090b", "#3b82f6", "#10b981"],
      typography: ["Inter", "font-black"],
      spacing: ["8px"],
    };

    // ── UI acceptance criteria for this screen ───────────────────────────────
    const uiAc: string[] = [
      ...(blueprintData?.uiuxPack?.ui_acceptance_criteria?.[contract.screen_name] ?? []),
    ];

    // ── Linked user stories resolved from derived IDs ────────────────────────
    const storyIds = contract.derived_from_story_ids ?? [];
    const allStories = blueprintData?.stories ?? [];
    const linkedStories = storyIds
      .map(id => allStories.find(s => s.id === id))
      .filter(Boolean)
      .slice(0, 4)
      .map(s => ({
        id: s!.id,
        title: s!.title,
        persona: s!.persona ?? "",
        story: (s!.story ?? "").slice(0, 280),
        objective: (s!.objective ?? "").slice(0, 180),
        flow: (s!.flow ?? []).slice(0, 5),
        ac: (s!.ac ?? []).slice(0, 5),
        preconditions: s!.preconditions ?? [],
        postconditions: s!.postconditions ?? [],
      }));

    // ── Theme Auto-Detection ───────────────────────────────────────────
    const primaryColor = designTokens.colors?.[0] ?? "#09090b";
    const isLight = (hex: string) => {
      if (!hex || typeof hex !== 'string' || hex[0] !== '#') return false;
      let r = 0, g = 0, b = 0;
      if (hex.length === 4) {
        r = parseInt(hex[1] + hex[1], 16);
        g = parseInt(hex[2] + hex[2], 16);
        b = parseInt(hex[3] + hex[3], 16);
      } else if (hex.length === 7) {
        r = parseInt(hex.slice(1, 3), 16);
        g = parseInt(hex.slice(3, 5), 16);
        b = parseInt(hex.slice(5, 7), 16);
      }
      return (r * 299 + g * 587 + b * 114) / 1000 > 128;
    };
    const theme = isLight(primaryColor) ? "light" : "dark";

    // ── Global App Shell (Blueprint-Derived) ──────────────────────────
    // Derive the shared app frame from the Blueprint IA. This is injected
    // as a mandatory block in every prompt to prevent sidebar/header drift.
    const ia = blueprintData?.uiuxPack?.information_architecture;
    const allNavItems: string[] = ia?.sections?.map((s: any) => s.name ?? s.label ?? String(s)).filter(Boolean) ?? [];
    // Find which nav item best matches the current screen
    const activeNav = allNavItems.find(item =>
      contract.screen_name.toLowerCase().includes(item.toLowerCase()) ||
      item.toLowerCase().includes(contract.screen_name.toLowerCase().split(" ")[0])
    ) ?? allNavItems[0] ?? "";

    const globalContext = allNavItems.length > 0 ? {
      app_name: projectName ?? blueprintData?.meta?.domain ?? "AIMARES",
      domain,
      layout: "left-sidebar",
      nav_items: allNavItems,
      active_nav: activeNav,
      header_left: "App Logo + Project Name",
      header_right: "Search + Notification Bell + User Avatar",
      primary_color: designTokens.colors?.[1] ?? primaryColor,
      surface_color: designTokens.colors?.[0] ?? "#1e293b",
      font_family: designTokens.typography?.[0] ?? "Inter",
    } : null;

    const base = (apiBase ?? "").replace(/\/$/, "") || "http://localhost:8000";
    const res = await fetch(`${base}/api/stitch/generate-screen`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        run_id: blueprintData?.meta?.run_id ?? null,
        screen_name: contract.screen_name,
        purpose: screenSpec?.purpose ?? "Main screen",
        components: screenSpec?.components ?? ["Layout", "Container", "Header"],
        domain,
        journey: screenSpec?.journey ?? null,
        states: screenSpec?.states ?? {},
        permissions_required: contract.permissions_required ?? [],
        design_tokens: designTokens,
        ui_acceptance_criteria: uiAc,
        linked_stories: linkedStories,
        project_name: projectName,
        reference_image_url: referenceImageUrl,
        theme,
        global_context: globalContext,
      }),
    });

    if (!res.ok) return null;
    const json = await res.json();
    return json.job_id ?? null;
  } catch (err) {
    console.error("[Stitch] triggerStitchGeneration error:", err);
    return null;
  }
}
