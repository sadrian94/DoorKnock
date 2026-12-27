export type Listing = { job_url: string; title: string; company: string; location: string;
  description?: string; workplace?: string; source?: string; minimum?: number | null; maximum?: number | null };
export type RecordSummary = {
  id: string | null; line: number | null; title: string; company: string; location: string | null;
  stage: string | null; applied_date: string | null;
};
export type Match = RecordSummary & { reasons: string[] };
export type SearchResult = RecordSummary & { matches: Match[]; related_count: number };
export type Comparison = {
  line: number; status: 'new' | 'existing' | 'review' | 'repeated' | 'invalid'; matches: Match[];
};

export function parseListings(input: string): Listing[] {
  const rows = input.split(/\r?\n/).filter(row => row.trim());
  if (!rows.length || rows.length > 50) throw new Error('Paste between 1 and 50 listings.');
  return rows.map((row, i) => {
    const fields = row.split('\t').map(field => field.trim());
    if (fields.length > 4 || fields[0].length > 4096 || fields.slice(1).some(field => field.length > 300))
      throw new Error('Check the columns or field lengths on row ' + (i + 1) + '.');
    const [job_url, title = '', company = '', location = ''] = fields;
    return { job_url, title, company, location };
  });
}
