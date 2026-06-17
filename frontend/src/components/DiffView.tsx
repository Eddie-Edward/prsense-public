import type { ChangedFile } from "../lib/types";

const changeTypeStyles: Record<string, string> = {
  added: "bg-emerald-500/15 text-emerald-300",
  deleted: "bg-red-500/15 text-red-300",
  renamed: "bg-violet-500/15 text-violet-300",
  modified: "bg-sky-500/15 text-sky-300",
};

function lineClass(type: string): string {
  if (type === "added") return "bg-emerald-500/10 text-emerald-200";
  if (type === "removed") return "bg-red-500/10 text-red-200";
  return "text-ink-300";
}

function marker(type: string): string {
  if (type === "added") return "+";
  if (type === "removed") return "-";
  return " ";
}

export function DiffView({ file }: { file: ChangedFile }) {
  return (
    <div className="card overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-ink-800 bg-ink-900/80 px-4 py-2">
        <div className="flex items-center gap-2 font-mono text-sm">
          <span className={`pill ${changeTypeStyles[file.change_type] ?? changeTypeStyles.modified}`}>
            {file.change_type}
          </span>
          <span className="text-ink-100">{file.path}</span>
        </div>
        <div className="flex items-center gap-3 text-xs">
          <span className="text-emerald-400">+{file.additions}</span>
          <span className="text-red-400">−{file.deletions}</span>
          {file.language && <span className="text-ink-500">{file.language}</span>}
        </div>
      </div>

      {file.is_binary ? (
        <div className="px-4 py-3 text-sm text-ink-400">Binary file not shown.</div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full border-collapse font-mono text-xs">
            <tbody>
              {file.hunks.map((hunk) => (
                <HunkRows key={hunk.id} hunk={hunk} />
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function HunkRows({ hunk }: { hunk: ChangedFile["hunks"][number] }) {
  return (
    <>
      <tr className="bg-ink-800/40 text-ink-400">
        <td className="select-none px-2 py-1 text-right" colSpan={2}>
          @@
        </td>
        <td className="px-2 py-1">
          @@ -{hunk.old_start},{hunk.old_lines} +{hunk.new_start},{hunk.new_lines} @@{" "}
          {hunk.section_heading ?? ""}
        </td>
      </tr>
      {hunk.lines.map((line, idx) => (
        <tr key={idx} className={lineClass(line.type)}>
          <td className="w-10 select-none px-2 py-0.5 text-right text-ink-600">
            {line.old_lineno ?? ""}
          </td>
          <td className="w-10 select-none px-2 py-0.5 text-right text-ink-600">
            {line.new_lineno ?? ""}
          </td>
          <td className="whitespace-pre px-2 py-0.5">
            <span className="select-none pr-2 text-ink-600">{marker(line.type)}</span>
            {line.content}
          </td>
        </tr>
      ))}
    </>
  );
}


