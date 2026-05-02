"use client";
// Step 4 — Capabilities (domain-reactive module cards + escape hatch)

import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { ChevronDown, ChevronUp, Plus, X, AlertTriangle, Plug2 } from "lucide-react";
import type { CapabilityItem } from "@/lib/contracts/intakeSchemaV2";
import { DOMAIN_CONFIGS, slugifyCustomModule, type DomainId } from "@/lib/domainConfig";
import { StepCard, FieldGroup } from "../ui/StepCard";

interface Props {
  data:     CapabilityItem[];
  domain:   DomainId | undefined;
  onChange: (caps: CapabilityItem[]) => void;
}

function toggleItem(arr: string[], val: string): string[] {
  return arr.includes(val) ? arr.filter(x => x !== val) : [...arr, val];
}

function makeCustomItem(label: string): CapabilityItem {
  return {
    module_id:      slugifyCustomModule(label),
    label,
    selected_flows: [],
    custom_flows:   [],
    integrations:   [],
    edge_cases:     "",
  };
}

// ── Expanded capability detail panel ─────────────────────────────────────────
function CapabilityDetail({
  item,
  domain,
  onUpdate,
}: {
  item:     CapabilityItem;
  domain:   DomainId | undefined;
  onUpdate: (patch: Partial<CapabilityItem>) => void;
}) {
  const [customFlowInput, setCustomFlowInput] = useState("");
  const [intInput, setIntInput]               = useState("");

  const modCfg = domain
    ? DOMAIN_CONFIGS[domain]?.modules.find(m => m.module_id === item.module_id) ?? null
    : null;

  const suggestedFlows = modCfg?.suggested_flows ?? [];
  const hasFlows = item.selected_flows.length + item.custom_flows.length > 0;

  function addCustomFlow(raw: string) {
    const v = raw.trim();
    if (v && !item.custom_flows.includes(v)) onUpdate({ custom_flows: [...item.custom_flows, v] });
    setCustomFlowInput("");
  }

  function addInt(raw: string) {
    const v = raw.trim();
    if (v && !item.integrations.includes(v)) onUpdate({ integrations: [...item.integrations, v] });
    setIntInput("");
  }

  return (
    <div className="space-y-4 pt-3 pb-1">
      {/* Completeness indicator */}
      <div className="flex items-center gap-2">
        {hasFlows
          ? <span className="text-xl px-2 py-0.5 rounded-full font-medium bg-success-bg text-success">✓ Flows defined</span>
          : <span className="flex items-center gap-1 text-xl px-2 py-0.5 rounded-full font-medium bg-warning-bg text-warning"><AlertTriangle className="w-3 h-3 shrink-0" /> Add at least 1 flow</span>
        }
      </div>

      {/* Suggested flows */}
      {suggestedFlows.length > 0 && (
        <FieldGroup label="Must-Have Flows" hint="Select common flows for this module.">
          <div className="flex flex-wrap gap-2">
            {suggestedFlows.map(flow => {
              const sel = item.selected_flows.includes(flow);
              return (
                <button
                  key={flow}
                  type="button"
                  onClick={() => onUpdate({ selected_flows: toggleItem(item.selected_flows, flow) })}
                  className={`px-2.5 py-1 rounded-lg text-xl font-medium border transition-all ${
                    sel ? "bg-accent-bg border-accent text-accent" : "bg-chip border-border-default/50 text-text-3 hover:bg-card-hover"
                  }`}
                >
                  {sel && "✓ "}{flow.replace(/_/g, " ")}
                </button>
              );
            })}
          </div>
        </FieldGroup>
      )}

      {/* Custom flows */}
      <FieldGroup label="Custom Flows" hint="Project-specific flows not in the list.">
        <div className="flex gap-2">
          <input
            type="text"
            value={customFlowInput}
            onChange={e => setCustomFlowInput(e.target.value)}
            placeholder="e.g. generate_discharge_summary"
            className="flex-1 rounded-lg px-4 py-2.5 text-2xl bg-card border border-white/10 hover:border-white/20 placeholder:text-text-5 text-text-1 focus:outline-none focus:border-blue-500/50 focus:ring-2 focus:ring-blue-500/20 transition-all shadow-inner"
            onKeyDown={e => { if (e.key === "Enter") { e.preventDefault(); addCustomFlow(customFlowInput); } }}
          />
          <button type="button" onClick={() => addCustomFlow(customFlowInput)} disabled={!customFlowInput.trim()}
            className="flex items-center gap-1.5 px-4 py-2.5 rounded-lg text-2xl font-semibold border transition-all disabled:opacity-40 disabled:bg-chip disabled:border-border-default disabled:text-text-4 bg-accent-solid border-accent text-white hover:brightness-110 cursor-pointer"
            style={customFlowInput.trim() ? { boxShadow: "0 0 16px var(--btn-glow)" } : undefined}
          >
            <Plus className="w-4 h-4" /> Add
          </button>
        </div>
        {item.custom_flows.length > 0 && (
          <div className="flex flex-wrap gap-1.5 mt-1">
            {item.custom_flows.map(f => (
              <span key={f} className="flex items-center gap-1 pl-2 pr-0.5 py-0.5 rounded text-xl border bg-chip border-border-default text-text-3">
                {f}
                <button type="button" onClick={() => onUpdate({ custom_flows: item.custom_flows.filter(x => x !== f) })}
                  className="ml-0.5 w-3.5 h-3.5 flex items-center justify-center hover:bg-danger/20 hover:text-danger rounded"><X className="w-2 h-2" /></button>
              </span>
            ))}
          </div>
        )}
      </FieldGroup>

      {/* Integrations */}
      <FieldGroup label="Integrations" hint="External systems this module needs (e.g. payment_gateway, SMS, EHR API).">
        <div className="flex gap-2">
          <input
            type="text"
            value={intInput}
            onChange={e => setIntInput(e.target.value)}
            placeholder="e.g. stripe, twilio, lab_system_api"
            className="flex-1 rounded-lg px-4 py-2.5 text-sm bg-card border border-white/10 hover:border-white/20 placeholder:text-text-5 text-text-1 focus:outline-none focus:border-blue-500/50 focus:ring-2 focus:ring-blue-500/20 transition-all shadow-inner"
            onKeyDown={e => { if (e.key === "Enter") { e.preventDefault(); addInt(intInput); } }}
          />
          <button type="button" onClick={() => addInt(intInput)} disabled={!intInput.trim()}
            className="flex items-center gap-1.5 px-4 py-2.5 rounded-lg text-sm font-semibold border transition-all disabled:opacity-40 disabled:bg-chip disabled:border-border-default disabled:text-text-4 bg-accent-solid border-accent text-white hover:brightness-110 cursor-pointer"
            style={intInput.trim() ? { boxShadow: "0 0 16px var(--btn-glow)" } : undefined}
          >
            <Plus className="w-4 h-4" /> Add
          </button>
        </div>
        {item.integrations.length > 0 && (
          <div className="flex flex-wrap gap-1.5 mt-1">
            {item.integrations.map(i => (
              <span key={i} className="flex items-center gap-1 pl-2 pr-0.5 py-0.5 rounded text-xl border bg-chip border-border-default text-text-3">
                <Plug2 className="w-2.5 h-2.5 text-text-4 shrink-0" /> {i}
                <button type="button" onClick={() => onUpdate({ integrations: item.integrations.filter(x => x !== i) })}
                  className="ml-0.5 w-3.5 h-3.5 flex items-center justify-center hover:bg-danger/20 hover:text-danger rounded"><X className="w-2 h-2" /></button>
              </span>
            ))}
          </div>
        )}
      </FieldGroup>

      {/* Edge cases */}
      <FieldGroup label="Edge Cases / Notes" hint="Optional: unusual scenarios or constraints for this module.">
        <textarea
          value={item.edge_cases ?? ""}
          onChange={e => onUpdate({ edge_cases: e.target.value })}
          placeholder="e.g. must handle offline mode for mobile users in low-connectivity areas"
          className="w-full rounded-lg border px-2.5 py-1.5 text-2xl transition-colors resize-none min-h-[56px]"
        />
      </FieldGroup>
    </div>
  );
}

// ── Module card (expandable) ──────────────────────────────────────────────────
function ModuleCard({
  moduleId,
  label,
  description,
  isSelected,
  item,
  domain,
  onToggle,
  onUpdate,
}: {
  moduleId:   string;
  label:      string;
  description: string;
  isSelected: boolean;
  item:       CapabilityItem | undefined;
  domain:     DomainId | undefined;
  onToggle:   () => void;
  onUpdate:   (patch: Partial<CapabilityItem>) => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const hasDetails = isSelected && item && (item.selected_flows.length + item.custom_flows.length + item.integrations.length > 0);

  return (
    <div
      className={`rounded-xl border overflow-hidden transition-all ${
        isSelected ? "border-accent bg-accent-bg ring-1 ring-accent/30" : "border-border-default/50 bg-card hover:bg-card-hover"
      }`}
    >
      <div
        className="flex items-start gap-3 p-3 cursor-pointer"
        onClick={() => {
          if (!isSelected) {
            onToggle();
            setExpanded(true);
          } else {
            setExpanded(!expanded);
          }
        }}
      >
        {/* Checkbox */}
        <div
          onClick={(e) => {
            e.stopPropagation();
            onToggle();
            if (!isSelected) setExpanded(true);
          }}
          className={`mt-0.5 w-4 h-4 rounded border flex items-center justify-center shrink-0 transition-all ${
            isSelected ? "border-accent-solid bg-accent-solid" : "border-border-strong bg-transparent"
          }`}
        >
          {isSelected && <span className="text-base text-white font-bold">✓</span>}
        </div>

        <div className="flex-1 min-w-0">
          <p className={`text-2xl font-medium ${isSelected ? "text-accent" : "text-text-1"}`}>{label}</p>
          <p className="text-xl mt-0.5 text-text-4">{description}</p>
          {hasDetails && (
            <p className="text-xl mt-1 text-text-5">
              {(item!.selected_flows.length + item!.custom_flows.length)} flows · {item!.integrations.length} integrations
            </p>
          )}
        </div>

        {isSelected && (
          <button
            type="button"
            onClick={e => { e.stopPropagation(); setExpanded(!expanded); }}
            className="shrink-0 mt-0.5 text-text-4 hover:text-text-2 transition-colors"
          >
            {expanded ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
          </button>
        )}
      </div>

      <AnimatePresence initial={false}>
        {isSelected && expanded && item && (
          <motion.div
            key="detail"
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1] }}
            style={{ overflow: "hidden" }}
          >
            <div className="px-4 pb-4 border-t border-border-default/50">
              <CapabilityDetail item={item} domain={domain} onUpdate={onUpdate} />
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

// ── Main component ────────────────────────────────────────────────────────────
export function StepCapabilities({ data, domain, onChange }: Props) {
  const [customInput, setCustomInput] = useState("");

  const domainModules = domain ? DOMAIN_CONFIGS[domain].modules : [];
  const selectedIds   = new Set(data.map(c => c.module_id));

  function getItem(moduleId: string): CapabilityItem | undefined {
    return data.find(c => c.module_id === moduleId);
  }

  function toggleModule(moduleId: string, label: string, description: string) {
    if (selectedIds.has(moduleId)) {
      onChange(data.filter(c => c.module_id !== moduleId));
    } else {
      const modCfg = domain ? DOMAIN_CONFIGS[domain].modules.find(m => m.module_id === moduleId) : null;
      onChange([...data, {
        module_id:      moduleId,
        label,
        selected_flows: [],
        custom_flows:   [],
        integrations:   modCfg?.integration_hints ?? [],
        edge_cases:     "",
      }]);
    }
  }

  function updateItem(moduleId: string, patch: Partial<CapabilityItem>) {
    onChange(data.map(c => c.module_id === moduleId ? { ...c, ...patch } : c));
  }

  function addCustom(raw: string) {
    const label = raw.trim();
    if (!label) return;
    const item = makeCustomItem(label);
    if (!selectedIds.has(item.module_id)) onChange([...data, item]);
    setCustomInput("");
  }

  return (
    <div className="space-y-5">
      <StepCard
        accent
        title="Capabilities"
        hint={domain ? `${DOMAIN_CONFIGS[domain].emoji} ${DOMAIN_CONFIGS[domain].label} modules — click to select, then expand to define must-have flows.` : "Select a domain first to see suggested modules."}
      >
        {!domain && (
          <div className="flex items-center gap-2 rounded-lg px-3 py-2 text-xl bg-white/[0.03] border border-white/5">
            <AlertTriangle className="w-3.5 h-3.5 text-text-5 shrink-0" />
            <span className="text-text-4">Return to Step 2 and select a domain first to see module suggestions.</span>
          </div>
        )}

        {domainModules.length > 0 && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
            {domainModules.map(mod => (
              <ModuleCard
                key={mod.module_id}
                moduleId={mod.module_id}
                label={mod.label}
                description={mod.description}
                isSelected={selectedIds.has(mod.module_id)}
                item={getItem(mod.module_id)}
                domain={domain}
                onToggle={() => toggleModule(mod.module_id, mod.label, mod.description)}
                onUpdate={(patch) => updateItem(mod.module_id, patch)}
              />
            ))}
          </div>
        )}

        {/* Summary */}
        <div className="flex items-center gap-2 pt-1 border-t border-border-default/50">
          <span className="text-xl text-text-4">
            {data.length === 0
              ? "Select at least one module above to continue"
              : `${data.length} module${data.length > 1 ? "s" : ""} selected`}
          </span>
        </div>
      </StepCard>

      {/* Custom capability escape hatch */}
      <StepCard title="Add Custom Capability" hint="Not in the list? Add a project-specific module with a free-text label.">
        <div className="flex gap-2">
          <input
            type="text"
            value={customInput}
            onChange={e => setCustomInput(e.target.value)}
            placeholder="e.g. AI Diagnosis Engine, Vendor Portal, Compliance Reporter..."
            className="flex-1 rounded-xl px-4 py-3 text-2xl bg-card border border-white/10 hover:border-white/20 placeholder:text-text-5 text-text-1 focus:outline-none focus:border-blue-500/50 focus:ring-2 focus:ring-blue-500/20 transition-all shadow-inner"
            onKeyDown={e => { if (e.key === "Enter") { e.preventDefault(); addCustom(customInput); } }}
          />
          <button
            type="button"
            onClick={() => addCustom(customInput)}
            disabled={!customInput.trim()}
            className="flex items-center gap-1.5 px-4 py-3 rounded-xl text-2xl font-medium border transition-all disabled:opacity-40 disabled:cursor-not-allowed bg-white/[0.04] border-white/10 text-text-2 hover:bg-white/[0.07] hover:border-white/20"
          >
            <Plus className="w-4 h-4" /> Add Custom
          </button>
        </div>

        {/* Custom caps display */}
        {data.filter(c => c.module_id.startsWith("custom:")).length > 0 && (
          <div className="space-y-2">
            {data.filter(c => c.module_id.startsWith("custom:")).map(cap => (
              <ModuleCard
                key={cap.module_id}
                moduleId={cap.module_id}
                label={cap.label ?? cap.module_id}
                description={`Custom module: ${cap.module_id}`}
                isSelected
                item={cap}
                domain={domain}
                onToggle={() => onChange(data.filter(c => c.module_id !== cap.module_id))}
                onUpdate={(patch) => updateItem(cap.module_id, patch)}
              />
            ))}
          </div>
        )}
      </StepCard>
    </div>
  );
}
