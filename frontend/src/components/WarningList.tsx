import { Warning } from "../api";

export function WarningList({ warnings }: { warnings: Warning[] }) {
  if (warnings.length === 0) {
    return <p className="alert alert-success">Замечаний автоматической проверки нет</p>;
  }
  return (
    <ul className="warnings">
      {warnings.map((warning, index) => (
        <li key={`${warning.code}-${index}`}>{warning.message}</li>
      ))}
    </ul>
  );
}
