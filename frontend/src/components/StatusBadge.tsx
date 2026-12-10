import { MaterialStatus, STATUS_LABELS } from "../api";

export function StatusBadge({ status }: { status: MaterialStatus }) {
  return <span className={`badge badge-${status}`}>{STATUS_LABELS[status]}</span>;
}
