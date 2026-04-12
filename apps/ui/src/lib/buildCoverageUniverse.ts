import type { UniverseGraph, UniverseCluster, UniverseLink, UniverseNode } from "@/types/traceability";

export interface UniverseStoryInput {
  id: string;
  title: string;
  journey: string;
  persona: string;
  screensCount: number;
  apisCount: number;
  modelsCount: number;
  nfrCount: number;
}

function clamp01(value: number) {
  return Math.max(0, Math.min(1, value));
}

function coverageScore(input: UniverseStoryInput): number {
  const ui = input.screensCount > 0 ? 40 : 0;
  const api = input.apisCount > 0 ? 40 : 0;
  const model = input.modelsCount > 0 ? 20 : 0;
  return ui + api + model;
}

function gapReasons(input: UniverseStoryInput): string[] {
  const reasons: string[] = [];
  if (input.screensCount === 0) reasons.push("No UI coverage");
  if (input.apisCount === 0) reasons.push("No API coverage");
  if (input.modelsCount === 0) reasons.push("No model coverage");
  if (input.nfrCount === 0) reasons.push("No linked NFR");
  return reasons;
}

function riskScore(input: UniverseStoryInput): number {
  let risk = 0;
  if (input.screensCount === 0) risk += 0.34;
  if (input.apisCount === 0) risk += 0.34;
  if (input.modelsCount === 0) risk += 0.22;
  if (input.nfrCount === 0) risk += 0.1;
  return clamp01(risk);
}

export interface BuildCoverageUniverseOptions {
  riskyOnly?: boolean;
  underCoveredOnly?: boolean;
  minClusterCoverage?: number;
}

export function buildCoverageUniverse(
  stories: UniverseStoryInput[],
  options?: BuildCoverageUniverseOptions,
): UniverseGraph {
  const {
    riskyOnly = false,
    underCoveredOnly = false,
    minClusterCoverage = 70,
  } = options ?? {};

  const baseNodes: UniverseNode[] = stories.map((story) => {
    const cov = {
      ui: story.screensCount > 0,
      api: story.apisCount > 0,
      model: story.modelsCount > 0,
    };
    const score = coverageScore(story);
    const risk = riskScore(story);
    const gaps = gapReasons(story);

    return {
      id: story.id,
      title: story.title || story.id,
      journey: story.journey || "Other",
      persona: story.persona || "Unknown",
      nfrCount: story.nfrCount,
      coverage: cov,
      coverageScore: score,
      riskScore: risk,
      gapReasons: gaps,
      position: [0, 0, 0],
    };
  });

  const byJourney = new Map<string, UniverseNode[]>();
  for (const node of baseNodes) {
    const key = node.journey || "Other";
    if (!byJourney.has(key)) byJourney.set(key, []);
    byJourney.get(key)!.push(node);
  }

  let clusters = Array.from(byJourney.entries()).map(([journey, nodes], index): UniverseCluster => {
    const fullyCoveredCount = nodes.filter((n) => n.coverageScore === 100).length;
    const riskyCount = nodes.filter((n) => n.riskScore >= 0.5).length;
    const averageCoverage = nodes.length > 0
      ? Math.round(nodes.reduce((sum, n) => sum + n.coverageScore, 0) / nodes.length)
      : 0;

    const clusterAngle = (index / Math.max(byJourney.size, 1)) * Math.PI * 2;
    const clusterOrbitRadius = Math.max(16, byJourney.size * 3.8);
    const clusterRadius = Math.max(2.8, Math.min(8.5, 2 + nodes.length * 0.55));

    return {
      id: `cluster__${journey}`,
      label: journey,
      position: [
        Math.cos(clusterAngle) * clusterOrbitRadius,
        ((index % 3) - 1) * 2.2,
        Math.sin(clusterAngle) * clusterOrbitRadius,
      ],
      radius: clusterRadius,
      nodeIds: nodes.map((n) => n.id),
      fullyCoveredCount,
      riskyCount,
      averageCoverage,
    };
  });

  if (underCoveredOnly) {
    clusters = clusters.filter((c) => c.averageCoverage < minClusterCoverage);
  }

  const allowedNodeIds = new Set(clusters.flatMap((c) => c.nodeIds));
  let nodes = baseNodes.filter((n) => allowedNodeIds.has(n.id));

  if (riskyOnly) {
    nodes = nodes.filter((n) => n.riskScore >= 0.5);
  }

  const survivingNodeIds = new Set(nodes.map((n) => n.id));
  clusters = clusters
    .map((cluster) => ({
      ...cluster,
      nodeIds: cluster.nodeIds.filter((id) => survivingNodeIds.has(id)),
    }))
    .filter((cluster) => cluster.nodeIds.length > 0);

  const clusterById = new Map(clusters.map((c) => [c.id, c]));
  const nodeToCluster = new Map<string, UniverseCluster>();
  for (const cluster of clusters) {
    for (const nodeId of cluster.nodeIds) {
      nodeToCluster.set(nodeId, cluster);
    }
  }

  nodes = nodes.map((node) => {
    const cluster = nodeToCluster.get(node.id);
    if (!cluster) return node;

    const members = cluster.nodeIds;
    const idx = members.indexOf(node.id);
    const angle = (idx / Math.max(members.length, 1)) * Math.PI * 2;
    const orbit = Math.max(1.4, cluster.radius * 0.62);
    const yWave = Math.sin(angle * 2) * 0.8;

    return {
      ...node,
      position: [
        cluster.position[0] + Math.cos(angle) * orbit,
        cluster.position[1] + yWave,
        cluster.position[2] + Math.sin(angle) * orbit,
      ],
    };
  });

  const links: UniverseLink[] = [];
  for (const cluster of clusters) {
    for (let i = 0; i < cluster.nodeIds.length; i++) {
      const current = cluster.nodeIds[i];
      const next = cluster.nodeIds[(i + 1) % cluster.nodeIds.length];
      if (current !== next && survivingNodeIds.has(current) && survivingNodeIds.has(next)) {
        links.push({ source: current, target: next });
      }
    }
  }

  const summary = {
    requirementNodes: nodes.length,
    coverageGaps: nodes.filter((n) => n.coverageScore < 100).length,
    nfrLinks: nodes.reduce((sum, n) => sum + n.nfrCount, 0),
    riskyNodes: nodes.filter((n) => n.riskScore >= 0.5).length,
    averageCoverage: nodes.length > 0
      ? Math.round(nodes.reduce((sum, n) => sum + n.coverageScore, 0) / nodes.length)
      : 0,
  };

  // Keep cluster metrics accurate post-filter.
  clusters = clusters.map((cluster) => {
    const cNodes = nodes.filter((n) => cluster.nodeIds.includes(n.id));
    return {
      ...cluster,
      fullyCoveredCount: cNodes.filter((n) => n.coverageScore === 100).length,
      riskyCount: cNodes.filter((n) => n.riskScore >= 0.5).length,
      averageCoverage: cNodes.length > 0
        ? Math.round(cNodes.reduce((sum, n) => sum + n.coverageScore, 0) / cNodes.length)
        : 0,
    };
  });

  return {
    nodes,
    clusters,
    links,
    summary,
  };
}
