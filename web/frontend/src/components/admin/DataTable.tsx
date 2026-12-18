import { Fragment, type ReactNode } from "react";

import { cn } from "@/lib/utils";

export interface Column<T> {
  key: string;
  header: string;
  render: (row: T) => ReactNode;
  className?: string;
  hideOnMobile?: boolean;
}

type RowId = string | number;

interface Props<T> {
  columns: Column<T>[];
  rows: T[];
  rowKey: (row: T) => RowId;
  onRowClick?: (row: T) => void;
  empty?: string;
  /** Tanlash rejimi yoqilgan bo'lsa — har bir qatorda checkbox chiqadi. */
  selectable?: boolean;
  selected?: RowId[];
  onSelectedChange?: (ids: RowId[]) => void;
  /** Guruh sarlavhasi (masalan, hudud): qiymat o'zgarganda alohida qator chiqadi. */
  groupBy?: (row: T) => string;
}

export function DataTable<T>({
  columns,
  rows,
  rowKey,
  onRowClick,
  empty,
  selectable,
  selected = [],
  onSelectedChange,
  groupBy,
}: Props<T>) {
  if (!rows.length) {
    return (
      <div className="surface rounded-lg p-10 text-center text-sm text-[rgb(var(--text-muted))]">
        {empty ?? "—"}
      </div>
    );
  }

  const ids = rows.map(rowKey);
  const allSelected = ids.length > 0 && ids.every((id) => selected.includes(id));
  const someSelected = !allSelected && ids.some((id) => selected.includes(id));

  const toggleAll = () => {
    if (!onSelectedChange) return;
    onSelectedChange(allSelected ? selected.filter((id) => !ids.includes(id)) : [...new Set([...selected, ...ids])]);
  };

  const toggleOne = (id: RowId) => {
    if (!onSelectedChange) return;
    onSelectedChange(selected.includes(id) ? selected.filter((item) => item !== id) : [...selected, id]);
  };

  return (
    <div className="surface overflow-hidden rounded-lg">
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-[rgb(var(--border))] bg-[rgb(var(--surface-muted))]">
              {selectable && (
                <th className="w-10 px-3 py-3">
                  <input
                    type="checkbox"
                    checked={allSelected}
                    ref={(node) => {
                      if (node) node.indeterminate = someSelected;
                    }}
                    onChange={toggleAll}
                    className="h-4 w-4 cursor-pointer accent-brand-600"
                    aria-label="Barchasini tanlash"
                  />
                </th>
              )}
              {columns.map((column) => (
                <th
                  key={column.key}
                  className={cn(
                    "px-4 py-3 text-left text-xs font-bold uppercase tracking-wide text-[rgb(var(--text-muted))]",
                    column.hideOnMobile && "hidden md:table-cell",
                    column.className,
                  )}
                >
                  {column.header}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-[rgb(var(--border))]">
            {rows.map((row, index) => {
              const id = rowKey(row);
              const isSelected = selected.includes(id);
              const group = groupBy?.(row);
              const showGroup = groupBy && (index === 0 || groupBy(rows[index - 1]) !== group);
              const groupIds = showGroup ? rows.filter((item) => groupBy!(item) === group).map(rowKey) : [];
              return (
                <Fragment key={id}>
                {showGroup && (
                  <tr className="bg-brand-50/70">
                    <td colSpan={columns.length + (selectable ? 1 : 0)} className="px-4 py-2">
                      <span className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-brand-800">
                        {selectable && onSelectedChange && (
                          <input
                            type="checkbox"
                            className="h-4 w-4 cursor-pointer accent-brand-600"
                            checked={groupIds.every((gid) => selected.includes(gid))}
                            onChange={() => {
                              const all = groupIds.every((gid) => selected.includes(gid));
                              onSelectedChange(
                                all ? selected.filter((sid) => !groupIds.includes(sid)) : [...new Set([...selected, ...groupIds])],
                              );
                            }}
                            aria-label={group}
                          />
                        )}
                        {group}
                        <span className="font-medium normal-case text-brand-700/70">({groupIds.length})</span>
                      </span>
                    </td>
                  </tr>
                )}
                <tr
                  onClick={() => onRowClick?.(row)}
                  className={cn(
                    "transition-colors hover:bg-[rgb(var(--surface-muted))]",
                    onRowClick && "cursor-pointer",
                    isSelected && "bg-brand-50 hover:bg-brand-50",
                  )}
                >
                  {selectable && (
                    <td className="w-10 px-3 py-3" onClick={(event) => event.stopPropagation()}>
                      <input
                        type="checkbox"
                        checked={isSelected}
                        onChange={() => toggleOne(id)}
                        className="h-4 w-4 cursor-pointer accent-brand-600"
                        aria-label="Tanlash"
                      />
                    </td>
                  )}
                  {columns.map((column) => (
                    <td
                      key={column.key}
                      className={cn(
                        "px-4 py-3 align-middle",
                        column.hideOnMobile && "hidden md:table-cell",
                        column.className,
                      )}
                    >
                      {column.render(row)}
                    </td>
                  ))}
                </tr>
                </Fragment>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function Pagination({
  page,
  pages,
  onChange,
}: {
  page: number;
  pages: number;
  onChange: (page: number) => void;
}) {
  if (pages <= 1) return null;
  return (
    <div className="flex items-center justify-center gap-2 pt-4">
      <button
        type="button"
        disabled={page <= 1}
        onClick={() => onChange(page - 1)}
        className="rounded-md border border-[rgb(var(--border))] px-3 py-1.5 text-sm disabled:opacity-40"
      >
        ←
      </button>
      <span className="px-2 text-sm text-[rgb(var(--text-muted))]">
        {page} / {pages}
      </span>
      <button
        type="button"
        disabled={page >= pages}
        onClick={() => onChange(page + 1)}
        className="rounded-md border border-[rgb(var(--border))] px-3 py-1.5 text-sm disabled:opacity-40"
      >
        →
      </button>
    </div>
  );
}
