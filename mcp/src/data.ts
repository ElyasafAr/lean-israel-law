import { Buffer } from "node:buffer";

export const kinds = [
  "external-faults", "internal-faults", "internal-unchecked", "cross-faults",
  "subdivision-faults", "ambiguous-sections", "duplicates", "not-in-force-refs",
  "registry-in-force-without-text",
] as const;

export type Kind = typeof kinds[number];
export type Proof = [claim: string, file: string, line: number];
type Evidence = {
  id: string;
  line: number;
  revision: number | null;
  instrument: string | null;
  source_line: number | null;
  site: string | null;
  candidates: string[];
  result: "unmatched" | "ambiguous" | "unchecked";
  explanation: string;
  citation: string | null;
};
export type Finding = [
  kind: Kind, lawId: string | null, csvLine: number, fields: Record<string, string>, proof: Proof | null,
  evidence: Evidence,
];

export type Snapshot = {
  commit: string;
  csv_commit: string;
  proof_digest: string | null;
  commit_date: string;
  counts: {
    latest_revision: string;
    kernel_proved: { internal_refs_checked: number; external_refs_checked: number };
  };
  upstream_reports_proofs_verified: boolean;
  finding_counts: Record<Kind, number>;
  finding_categories: Record<Kind, {
    label: [string, string]; method: [string, string]; reason: [string, string]; unit: [string, string];
  }>;
  finding_page_size: number;
  areas: [he: string, en: string][];
  areas_source: string;
  areas_retrieved: string;
};

export type Law = {
  id: string;
  revision: number;
  title: string;
  display_title: string;
  knesset_id: number | null;
  lean_checks: {
    total: number;
    internal_faults_including_unchecked: number;
    external_faults: number;
  };
  proofs: { internal: Proof; external: Proof };
  sections: [
    context: string, label: string, subdivisions: string[], excerpts?: [field: string, text: string][],
  ][];
  registry_status: [status: string, csvLine: number] | null;
  areas: number[];
  areas_from: string | null;
  areas_method: string | null;
  has_findings: boolean;
};

export interface Assets {
  fetch(request: Request): Promise<Response>;
}

// Static assets are immutable for a Worker version. Only keep decoded values
// across requests, since a pending fetch belongs to the request that started it.
const decodedIndexes = new WeakMap<Assets, Map<string, string>>();

export class SnapshotData {
  constructor(private readonly assets: Assets) {}

  private async fetch(path: string) {
    return this.assets.fetch(new Request("https://snapshot.invalid/" + path));
  }

  async index(path: string) {
    let indexes = decodedIndexes.get(this.assets);
    if (!indexes) {
      indexes = new Map();
      decodedIndexes.set(this.assets, indexes);
    }
    const cached = indexes.get(path);
    if (cached !== undefined) return cached;

    const response = await this.fetch(path);
    if (!response.ok) throw new Error("Snapshot index unavailable");
    const decoded = Buffer.from(await response.arrayBuffer()).toString("utf16le");
    indexes.set(path, decoded);
    return decoded;
  }

  async json<T>(path: string): Promise<T> {
    const response = await this.fetch(path);
    if (!response.ok) throw new Error("Snapshot asset unavailable");
    return response.json() as Promise<T>;
  }

  async law(id: string): Promise<Law | null> {
    const response = await this.fetch("laws/" + id + ".json");
    if (response.status === 404) return null;
    if (!response.ok) throw new Error("Snapshot law unavailable");
    return response.json() as Promise<Law>;
  }

  async findings(snapshot: Snapshot, kind: Kind | undefined, offset: number, limit: number) {
    const selectedKinds: readonly Kind[] = kind ? [kind] : kinds;
    const total = selectedKinds.reduce((sum, key) => sum + snapshot.finding_counts[key], 0);
    const pageSize = snapshot.finding_page_size;
    const chunks: Promise<Finding[]>[] = [];
    let start = 0;
    for (const key of selectedKinds) {
      const count = snapshot.finding_counts[key];
      const first = Math.max(0, offset - start);
      const end = Math.min(count, offset + limit - start);
      start += count;
      for (let position = first; position < end;) {
        const chunk = Math.floor(position / pageSize);
        const chunkStart = chunk * pageSize;
        const stop = Math.min(end, chunkStart + pageSize);
        const positionInChunk = position - chunkStart;
        chunks.push(this.json<Finding[]>(`findings/${key}/${chunk}.json`)
          .then(rows => rows.slice(positionInChunk, stop - chunkStart)));
        position = stop;
      }
    }
    return { items: (await Promise.all(chunks)).flat(), total };
  }
}
