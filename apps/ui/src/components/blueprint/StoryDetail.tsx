// apps/ui/src/components/blueprint/StoryDetail.tsx
import { Badge } from "@/components/ui/badge";
import { Target, ListChecks, Footprints, Tag, Link2, Cpu, Wrench } from "lucide-react";
import type { Story, DevPlan } from "@/types/blueprint";

interface StoryDetailProps {
  story: Story;
  devPlan: DevPlan | null;
}

// ── Priority badge derived from tags ──────────────────────────────────────────
function getPriority(tags: string[]): { label: string; className: string } {
  if (tags.includes("critical") || tags.includes("security"))
    return {
      label: "P1 — CRITICAL",
      className: "bg-red-500/15 text-red-300 border-red-500/25",
    };
  if (
    tags.includes("core") ||
    tags.includes("billing") ||
    tags.includes("payment")
  )
    return {
      label: "P2 — HIGH",
      className: "bg-orange-500/15 text-orange-300 border-orange-500/25",
    };
  if (tags.includes("optional") || tags.includes("enhancement"))
    return {
      label: "P3 — LOW",
      className: "bg-slate-500/15 text-slate-400 border-slate-600/25",
    };
  return {
    label: "P2 — MEDIUM",
    className: "bg-blue-500/15 text-blue-300 border-blue-500/25",
  };
}

// ── Tag chip color ─────────────────────────────────────────────────────────────
function tagColor(tag: string): string {
  if (["security", "critical", "auth"].includes(tag))
    return "bg-red-500/10 text-red-300 border-red-500/20";
  if (["core", "billing", "payment"].includes(tag))
    return "bg-orange-500/10 text-orange-300 border-orange-500/20";
  if (["optional", "enhancement"].includes(tag))
    return "bg-slate-500/10 text-slate-400 border-slate-600/20";
  return "bg-indigo-500/10 text-indigo-300 border-indigo-500/20";
}

export function StoryDetail({ story, devPlan }: StoryDetailProps) {
  // Dev tasks where this story.id appears in task.story_ids
  const linkedTasks =
    devPlan?.tasks?.filter((t) => t.story_ids?.includes(story.id)) ?? [];

  // API calls from ui_contracts where this story.id appears in derived_from_story_ids
  const linkedApis =
    devPlan?.ui_contracts
      ?.filter((c) => c.derived_from_story_ids?.includes(story.id))
      .flatMap((c) => c.api_calls ?? []) ?? [];

  const priority = getPriority(story.tags);

  return (
    <div className="border-t border-slate-700/30 bg-slate-900/60 px-6 py-6 space-y-6">

      {/* ── Story text card ──────────────────────────────────────── */}
      <div className="rounded-lg bg-slate-800/50 border border-slate-700/30 p-5">
        <div className="flex items-start justify-between gap-6">
          <p className="text-[10px] text-slate-100 leading-relaxed italic flex-1">
            &ldquo;{story.story}&rdquo;
          </p>
          <span
            className={`shrink-0 text-[8px] font-bold px-3 py-1 rounded-md border ${priority.className}`}
          >
            {priority.label}
          </span>
        </div>
      </div>

      {/* ── Objective ──────────────────────────────────────────────── */}
      {story.objective && (
        <div className="flex items-start gap-3">
          <div className="flex items-center justify-center w-7 h-7 rounded-md bg-emerald-500/10 shrink-0 mt-0.5">
            <Target className="h-3.5 w-3.5 text-emerald-400" />
          </div>
          <div>
            <p className="text-[8px] font-semibold uppercase tracking-wider text-slate-500 mb-1">
              Objective
            </p>
            <p className="text-[10px] text-slate-200 leading-relaxed">{story.objective}</p>
          </div>
        </div>
      )}

      {/* ── Flow & AC side by side ──────────────────────────────── */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">

        {/* User Flow */}
        {story.flow?.length > 0 && (
          <div className="rounded-lg border border-slate-700/30 bg-slate-800/30 p-4">
            <div className="flex items-center gap-2 mb-3">
              <Footprints className="h-4 w-4 text-indigo-400" />
              <p className="text-[8px] font-semibold uppercase tracking-wider text-slate-400">
                User Flow
              </p>
              <span className="text-[8px] text-slate-600 ml-auto">{story.flow.length} steps</span>
            </div>
            <ol className="space-y-2.5">
              {story.flow.map((step, i) => (
                <li key={i} className="flex gap-3 text-[10px] text-slate-200 leading-snug">
                  <span className="shrink-0 w-6 h-6 rounded-full bg-indigo-500/15 text-indigo-300 flex items-center justify-center text-[8px] font-bold border border-indigo-500/20">
                    {i + 1}
                  </span>
                  <span className="pt-0.5">{step}</span>
                </li>
              ))}
            </ol>
          </div>
        )}

        {/* Acceptance Criteria */}
        {story.ac?.length > 0 && (
          <div className="rounded-lg border border-slate-700/30 bg-slate-800/30 p-4">
            <div className="flex items-center gap-2 mb-3">
              <ListChecks className="h-4 w-4 text-emerald-400" />
              <p className="text-[8px] font-semibold uppercase tracking-wider text-slate-400">
                Acceptance Criteria
              </p>
              <span className="text-[8px] text-slate-600 ml-auto">{story.ac.length} items</span>
            </div>
            <ul className="space-y-2.5">
              {story.ac.slice(0, 8).map((criterion, i) => (
                <li key={i} className="flex gap-3 text-[10px] text-slate-200 leading-snug">
                  <span className="shrink-0 w-6 h-6 rounded-full bg-emerald-500/15 text-emerald-400 flex items-center justify-center text-[8px] border border-emerald-500/20">
                    ✓
                  </span>
                  <span className="pt-0.5">{criterion}</span>
                </li>
              ))}
              {story.ac.length > 8 && (
                <li className="text-[10px] text-slate-500 italic pl-9">
                  +{story.ac.length - 8} more criteria
                </li>
              )}
            </ul>
          </div>
        )}
      </div>

      {/* ── Tags row ───────────────────────────────────────────────── */}
      {story.tags?.length > 0 && (
        <div className="flex items-center gap-3">
          <Tag className="h-3.5 w-3.5 text-slate-500 shrink-0" />
          <div className="flex flex-wrap gap-2">
            {story.tags.map((tag) => (
              <span
                key={tag}
                className={`text-[8px] px-2.5 py-1 rounded-md border font-medium ${tagColor(tag)}`}
              >
                {tag}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* ── Cross-references: NFRs · APIs · Tasks ──────────────── */}
      {(story.linked_nfr_ids?.length > 0 ||
        linkedApis.length > 0 ||
        linkedTasks.length > 0) && (
        <div className="rounded-lg border border-slate-700/30 bg-slate-800/30 p-4 space-y-4">
          <div className="flex items-center gap-2">
            <Link2 className="h-4 w-4 text-slate-500" />
            <p className="text-[8px] font-semibold uppercase tracking-wider text-slate-400">
              Cross-References
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">

            {story.linked_nfr_ids?.length > 0 && (
              <div>
                <p className="text-[8px] font-medium text-purple-300/80 mb-2 flex items-center gap-1.5">
                  <span className="w-2 h-2 rounded-full bg-purple-400 inline-block" />
                  Linked NFRs ({story.linked_nfr_ids.length})
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {story.linked_nfr_ids.map((nfr) => (
                    <Badge
                      key={nfr}
                      variant="outline"
                      className="text-[8px] border-purple-500/25 text-purple-300 bg-purple-500/8 py-0.5"
                    >
                      {nfr}
                    </Badge>
                  ))}
                </div>
              </div>
            )}

            {linkedApis.length > 0 && (
              <div>
                <p className="text-[8px] font-medium text-yellow-300/80 mb-2 flex items-center gap-1.5">
                  <Cpu className="h-3 w-3" />
                  API Calls ({linkedApis.length})
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {linkedApis.map((api, i) => (
                    <Badge
                      key={i}
                      variant="outline"
                      className="text-[8px] border-yellow-500/25 text-yellow-300 bg-yellow-500/8 font-mono py-0.5"
                    >
                      {api.method} {api.path}
                    </Badge>
                  ))}
                </div>
              </div>
            )}

            {linkedTasks.length > 0 && (
              <div>
                <p className="text-[8px] font-medium text-slate-300/80 mb-2 flex items-center gap-1.5">
                  <Wrench className="h-3 w-3" />
                  Dev Tasks ({linkedTasks.length})
                </p>
                <div className="flex flex-wrap gap-1.5">
                  {linkedTasks.map((task, i) => (
                    <Badge
                      key={task.id ?? task.title ?? i}
                      variant="outline"
                      className="text-[8px] border-slate-500/25 text-slate-300 bg-slate-700/30 py-0.5"
                    >
                      {task.title}
                    </Badge>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
