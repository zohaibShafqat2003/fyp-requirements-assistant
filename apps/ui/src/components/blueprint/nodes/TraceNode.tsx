// apps/ui/src/components/blueprint/nodes/TraceNode.tsx
"use client";

import { memo } from "react";
import { Handle, Position } from "@xyflow/react";
import type { NodeProps, Node } from "@xyflow/react";
import type { TraceNodeData } from "@/types/traceability";
import { StoryMacroNode } from "./StoryMacroNode";
import { ApiMacroNode } from "./ApiMacroNode";
import { ScreenMacroNode } from "./ScreenMacroNode";
import { ModelMacroNode } from "./ModelMacroNode";
import { NfrMacroNode } from "./NfrMacroNode";

type TraceNodeType = Node<TraceNodeData, "traceNode">;

export const TraceNodeComponent = memo(function TraceNodeComponent({
  data,
  selected,
}: NodeProps<TraceNodeType>) {
  // Route to the rich Macro Nodes
  if (data.nodeType === "story")     return <StoryMacroNode data={data} />;
  if (data.nodeType === "api")       return <ApiMacroNode data={data} />;
  if (data.nodeType === "screen")    return <ScreenMacroNode data={data} />;
  if (data.nodeType === "datamodel") return <ModelMacroNode data={data} />;
  if (data.nodeType === "nfr")       return <NfrMacroNode data={data} />;

  // Initial fallback/type-safety
  return (
    <div className="p-4 bg-slate-800 rounded-lg text-white border border-slate-600 font-mono text-xs">
      Node Data Unmapped
    </div>
  );
});
