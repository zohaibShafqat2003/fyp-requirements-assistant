"use client";

import { useEffect, useMemo, useState } from "react";
import { Sparkles, RefreshCw, ExternalLink, Loader2, AlertTriangle, Route, Play, MousePointerClick } from "lucide-react";
import { motion } from "framer-motion";
import type { BlueprintData, UIContract, ScreenSpec } from "@/types/blueprint";
import { useStitchStore } from "@/stores/useStitchStore";
import { triggerStitchGeneration } from "@/lib/triggerStitchGeneration";
import { cn } from "@/lib/utils";

interface Props {
  data: BlueprintData;
  apiBase: string;
}

interface Hotspot {
  id: string;
  label: string;
  target: string;
  x: number;
  y: number;
  w: number;
  h: number;
}

function normalizeBase(apiBase: string): string {
  return (apiBase ?? "").replace(/\/$/, "") || "http://localhost:8000";
}

function norm(s: string): string {
  return s.toLowerCase().replace(/[_\-\s]+/g, " ").trim();
}

function mapNavToScreen(navLabel: string, screens: ScreenSpec[]): string | null {
  const n = norm(navLabel);
  const exact = screens.find((s) => norm(s.name) === n);
  if (exact) return exact.name;
  const contains = screens.find((s) => norm(s.name).includes(n) || n.includes(norm(s.name)));
  return contains?.name ?? null;
}

export function StitchPrototypePanel({ data, apiBase }: Props) {
  const screens = data.uiuxPack?.screens ?? [];
  const contracts = data.uiuxPack?.ui_contracts ?? [];
  const navigation = data.uiuxPack?.information_architecture?.navigation ?? [];

  const navMappedScreens = useMemo(
    () => navigation.map((item) => mapNavToScreen(item, screens)).filter((v): v is string => Boolean(v)),
    [navigation, screens],
  );

  const flowScreens = useMemo(() => {
    const screenNames = screens.map((s) => s.name);
    const contractNames = contracts.map((c) => c.screen_name);
    const source = navMappedScreens.length > 0
      ? [...navMappedScreens, ...screenNames, ...contractNames]
      : [...screenNames, ...contractNames];
    return Array.from(new Set(source));
  }, [navMappedScreens, screens, contracts]);

  const defaultScreen = flowScreens[0] ?? contracts[0]?.screen_name ?? screens[0]?.name ?? "";
  const [selectedScreen, setSelectedScreen] = useState<string>(defaultScreen);
  const [interactiveMode, setInteractiveMode] = useState(true);

  const setJobState = useStitchStore((state) => state.setJobState);
  const getJobState = useStitchStore((state) => state.getJobState);
  const pollActiveJobs = useStitchStore((state) => state.pollActiveJobs);
  const jobs = useStitchStore((state) => state.jobs);

  const base = normalizeBase(apiBase);

  const selectedContract: UIContract | undefined = useMemo(
    () => contracts.find((c) => c.screen_name === selectedScreen),
    [contracts, selectedScreen],
  );

  const selectedSpec: ScreenSpec | undefined = useMemo(
    () => screens.find((s) => s.name === selectedScreen),
    [screens, selectedScreen],
  );

  const selectedJob = getJobState(selectedScreen);

  useEffect(() => {
    if (!selectedScreen || flowScreens.length === 0) return;
    const current = getJobState(selectedScreen);
    if (current.htmlUrl || current.imgUrl) return;

    const firstRenderable = flowScreens.find((name) => {
      const state = getJobState(name);
      return Boolean(state.htmlUrl || state.imgUrl);
    });

    if (firstRenderable && firstRenderable !== selectedScreen) {
      setSelectedScreen(firstRenderable);
    }
  }, [selectedScreen, flowScreens, getJobState, jobs]);

  const relatedScreens = useMemo(() => {
    const current = screens.find((s) => s.name === selectedScreen);
    if (!current) return [];
    const currentJourney = current.journey ?? "";
    return screens
      .filter((s) => s.name !== selectedScreen)
      .filter((s) => (s.journey ?? "") === currentJourney || navMappedScreens.includes(s.name))
      .slice(0, 6)
      .map((s) => s.name);
  }, [screens, selectedScreen, navMappedScreens]);

  const currentIndex = useMemo(() => flowScreens.findIndex((s) => s === selectedScreen), [flowScreens, selectedScreen]);
  const prevScreen = currentIndex > 0 ? flowScreens[currentIndex - 1] : null;
  const nextScreen = currentIndex >= 0 && currentIndex < flowScreens.length - 1 ? flowScreens[currentIndex + 1] : null;

  const hotspots = useMemo<Hotspot[]>(() => {
    const list: Hotspot[] = [];

    if (nextScreen) {
      list.push({
        id: `next-${nextScreen}`,
        label: `Continue to ${nextScreen.replace(/_/g, " ")}`,
        target: nextScreen,
        x: 72,
        y: 84,
        w: 24,
        h: 10,
      });
    }

    if (prevScreen) {
      list.push({
        id: `back-${prevScreen}`,
        label: `Back to ${prevScreen.replace(/_/g, " ")}`,
        target: prevScreen,
        x: 4,
        y: 84,
        w: 20,
        h: 10,
      });
    }

    const sideTargets = relatedScreens.slice(0, 4);
    sideTargets.forEach((target, idx) => {
      list.push({
        id: `nav-${target}`,
        label: target.replace(/_/g, " "),
        target,
        x: 2,
        y: 12 + idx * 12,
        w: 26,
        h: 9,
      });
    });

    return list;
  }, [nextScreen, prevScreen, relatedScreens]);

  const htmlPreviewUrl = selectedJob.htmlUrl
    ? `${base}/api/stitch/proxy-html?url=${encodeURIComponent(selectedJob.htmlUrl)}`
    : null;

  const handleGenerate = async () => {
    if (!selectedScreen || !selectedContract) return;
    setJobState(selectedScreen, { status: "generating" });

    const jobId = await triggerStitchGeneration(
      selectedContract,
      selectedSpec,
      data,
      data.meta.domain ?? undefined,
      undefined,
      apiBase,
    );

    if (jobId) {
      setJobState(selectedScreen, { jobId, status: "generating" });
      return;
    }
    setJobState(selectedScreen, { status: "failed" });
  };

  const handleGenerateConnectedFlow = async () => {
    for (const screenName of flowScreens) {
      const state = getJobState(screenName);
      if (state.status === "generating" || state.status === "complete") continue;
      const contract = contracts.find((c) => c.screen_name === screenName);
      const spec = screens.find((s) => s.name === screenName);
      if (!contract) continue;

      setJobState(screenName, { status: "generating" });
      const jobId = await triggerStitchGeneration(
        contract,
        spec,
        data,
        data.meta.domain ?? undefined,
        undefined,
        apiBase,
      );
      if (jobId) {
        setJobState(screenName, { jobId, status: "generating" });
      } else {
        setJobState(screenName, { status: "failed" });
      }
    }
  };

  const canRender = Boolean(selectedJob.htmlUrl || selectedJob.imgUrl);

  if (!data.uiuxPack || (screens.length === 0 && contracts.length === 0)) {
    return (
      <div className="h-full flex items-center justify-center p-10">
        <div className="max-w-xl w-full rounded-2xl border border-white/10 bg-zinc-900/40 p-8 text-center">
          <p className="text-sm font-black uppercase tracking-widest text-zinc-300">No Stitch Prototype Context</p>
          <p className="mt-3 text-sm text-zinc-500">
            UI/UX screens or contracts are missing for this run. Generate UI/UX specs first, then open View Prototype.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="h-full w-full flex bg-zinc-950 text-zinc-100 overflow-hidden">
      <main className="flex-1 min-w-0 flex flex-col overflow-hidden">
        <div className="h-16 shrink-0 border-b border-white/5 px-5 flex items-center justify-between bg-zinc-900/30">
          <div className="min-w-0">
            <p className="text-[10px] font-black uppercase tracking-[0.2em] text-zinc-500">Connected Prototype</p>
            <p className="text-sm font-black uppercase tracking-wider truncate">
              {selectedScreen ? selectedScreen.replace(/_/g, " ") : "Select Screen"}
            </p>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => setInteractiveMode((v) => !v)}
              className={cn(
                "h-10 px-3 rounded-lg text-xs font-bold uppercase tracking-widest flex items-center gap-2",
                interactiveMode
                  ? "bg-indigo-600 hover:bg-indigo-500 text-white"
                  : "bg-zinc-800 hover:bg-zinc-700 text-zinc-300"
              )}
            >
              <MousePointerClick className="w-3.5 h-3.5" />
              {interactiveMode ? "Interactive On" : "Interactive Off"}
            </button>

            <button
              onClick={handleGenerateConnectedFlow}
              className="h-10 px-3 rounded-lg bg-blue-600 hover:bg-blue-500 text-xs font-bold uppercase tracking-widest flex items-center gap-2"
            >
              <Play className="w-3.5 h-3.5" />
              Generate Flow
            </button>

            <button
              onClick={() => pollActiveJobs(apiBase)}
              className="h-10 px-3 rounded-lg bg-zinc-800 hover:bg-zinc-700 text-xs font-bold uppercase tracking-widest flex items-center gap-2"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              Refresh
            </button>

            <button
              onClick={handleGenerate}
              disabled={!selectedContract || selectedJob.status === "generating"}
              className="h-10 px-3 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:bg-zinc-800 disabled:text-zinc-600 text-xs font-bold uppercase tracking-widest flex items-center gap-2"
            >
              {selectedJob.status === "generating" ? (
                <>
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  Generating
                </>
              ) : (
                <>
                  <Sparkles className="w-3.5 h-3.5" />
                  {selectedJob.status === "complete" ? "Regenerate" : "Generate"}
                </>
              )}
            </button>

            <a
              href={htmlPreviewUrl ?? undefined}
              target="_blank"
              rel="noreferrer"
              className={cn(
                "h-10 px-3 rounded-lg text-xs font-bold uppercase tracking-widest flex items-center gap-2",
                htmlPreviewUrl
                  ? "bg-zinc-800 hover:bg-zinc-700 text-zinc-200"
                  : "bg-zinc-900 text-zinc-600 pointer-events-none"
              )}
            >
              <ExternalLink className="w-3.5 h-3.5" />
              Open
            </a>
          </div>
        </div>

        <div className="shrink-0 border-b border-white/5 bg-zinc-950/90 px-4 py-3">
          <div className="flex items-center gap-2 mb-2">
            <Route className="w-4 h-4 text-blue-400" />
            <p className="text-[10px] font-black uppercase tracking-[0.2em] text-zinc-500">Prototype Routes</p>
          </div>
          <div className="flex items-center gap-2 overflow-x-auto scrollbar-none pb-1">
            {flowScreens.map((screenName) => {
              const state = getJobState(screenName);
              const isActive = screenName === selectedScreen;
              return (
                <button
                  key={screenName}
                  onClick={() => setSelectedScreen(screenName)}
                  className={cn(
                    "px-3 py-2 rounded-lg border text-[10px] font-black uppercase tracking-widest whitespace-nowrap transition-all",
                    isActive
                      ? "bg-blue-500/20 border-blue-500/40 text-blue-300"
                      : "bg-zinc-900 border-white/10 text-zinc-400 hover:text-zinc-200"
                  )}
                >
                  {screenName.replace(/_/g, " ")}
                  <span className="ml-2 text-[9px] text-zinc-500">{state.status}</span>
                </button>
              );
            })}
          </div>
          {relatedScreens.length > 0 && (
            <div className="mt-3 flex items-center gap-2 overflow-x-auto scrollbar-none">
              <span className="text-[9px] font-black uppercase tracking-[0.2em] text-zinc-600">Next</span>
              {relatedScreens.map((screenName) => (
                <button
                  key={screenName}
                  onClick={() => setSelectedScreen(screenName)}
                  className="px-2.5 py-1.5 rounded-md bg-zinc-900 border border-white/10 text-[10px] font-bold uppercase tracking-wide text-zinc-300 hover:bg-zinc-800"
                >
                  {screenName.replace(/_/g, " ")}
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="flex-1 overflow-auto p-4">
          {!canRender && (
            <div className="h-full rounded-2xl border border-dashed border-white/10 bg-zinc-900/30 flex items-center justify-center p-8 text-center">
              <div>
                <AlertTriangle className="w-8 h-8 text-zinc-600 mx-auto" />
                <p className="mt-3 text-sm font-black uppercase tracking-widest text-zinc-300">No Prototype Yet</p>
                <p className="mt-2 text-sm text-zinc-500">Generate this screen to render Stitch HTML or screenshot output.</p>
              </div>
            </div>
          )}

          {canRender && (
            <motion.div
              key={selectedScreen}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              className="rounded-2xl border border-white/10 bg-zinc-900/30 overflow-hidden relative"
            >
              {htmlPreviewUrl ? (
                <div className="relative min-h-[850px]">
                  <iframe
                    src={htmlPreviewUrl}
                    title={`Stitch HTML ${selectedScreen}`}
                    className="w-full min-h-[850px] border-0 bg-white"
                    sandbox="allow-forms allow-modals allow-popups allow-same-origin allow-scripts"
                    referrerPolicy="no-referrer"
                  />
                  {interactiveMode && hotspots.length > 0 && (
                    <div className="absolute inset-0 pointer-events-none">
                      {hotspots.map((hs) => (
                        <button
                          key={hs.id}
                          onClick={() => setSelectedScreen(hs.target)}
                          className="absolute pointer-events-auto border border-indigo-400/70 bg-indigo-500/20 text-white text-[10px] font-bold uppercase tracking-wide rounded-md hover:bg-indigo-500/35 transition-colors"
                          style={{
                            left: `${hs.x}%`,
                            top: `${hs.y}%`,
                            width: `${hs.w}%`,
                            height: `${hs.h}%`,
                          }}
                          title={hs.label}
                        >
                          <span className="px-1">{hs.label}</span>
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              ) : (
                <div className="p-6 relative">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={selectedJob.imgUrl ?? ""}
                    alt={selectedScreen}
                    className="w-full h-auto rounded-xl border border-white/10"
                  />
                  {interactiveMode && hotspots.length > 0 && (
                    <div className="absolute inset-6 pointer-events-none">
                      {hotspots.map((hs) => (
                        <button
                          key={hs.id}
                          onClick={() => setSelectedScreen(hs.target)}
                          className="absolute pointer-events-auto border border-indigo-400/70 bg-indigo-500/20 text-white text-[10px] font-bold uppercase tracking-wide rounded-md hover:bg-indigo-500/35 transition-colors"
                          style={{
                            left: `${hs.x}%`,
                            top: `${hs.y}%`,
                            width: `${hs.w}%`,
                            height: `${hs.h}%`,
                          }}
                          title={hs.label}
                        >
                          <span className="px-1">{hs.label}</span>
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </motion.div>
          )}
        </div>
      </main>
    </div>
  );
}
