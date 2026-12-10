const STEPS = ["Исходный текст", "Факты", "Текст публикации", "Публикация"];

export function WorkflowSteps({ current }: { current: number }) {
  return (
    <ol className="steps" aria-label="Этапы подготовки публикации">
      {STEPS.map((label, index) => {
        const step = index + 1;
        const className = step < current ? "done" : step === current ? "current" : "";
        return (
          <li key={label} className={className} aria-current={step === current ? "step" : undefined}>
            {label}
          </li>
        );
      })}
    </ol>
  );
}
