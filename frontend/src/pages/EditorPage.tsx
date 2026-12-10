import { useEffect, useState } from "react";
import { Navigate, useNavigate, useParams } from "react-router-dom";
import {
  api,
  FactCheck,
  hasPersonalData,
  isReadyToPublish,
  Material,
  SECTION_TITLES,
  STATUS_LABELS,
  SUBTYPE_LABELS,
} from "../api";
import { CorrectionDialog } from "../components/CorrectionDialog";
import { DocumentEditor } from "../components/DocumentEditor";
import { PostPreview } from "../components/PostPreview";
import { StatusBadge } from "../components/StatusBadge";
import { WarningList } from "../components/WarningList";
import { WorkflowSteps } from "../components/WorkflowSteps";
import { useUnsavedChanges } from "../useUnsavedChanges";

export function EditorPage() {
  const { id } = useParams();
  const materialId = Number(id);

  const [material, setMaterial] = useState<Material | null>(null);
  const [loadError, setLoadError] = useState("");
  useEffect(() => {
    let active = true;
    setMaterial(null);
    setLoadError("");
    api.getMaterial(materialId)
      .then((next) => { if (active) setMaterial(next); })
      .catch((err: Error) => { if (active) setLoadError(err.message); });
    return () => { active = false; };
  }, [materialId]);

  if (!material) {
    return loadError ? <p className="alert alert-error">{loadError}</p> : <p>Загрузка…</p>;
  }
  if (material.preparation || !material.latest_version) {
    return <Navigate to={`/materials/${materialId}/facts`} replace />;
  }
  return <PublicationEditor key={materialId} initial={material} />;
}

function PublicationEditor({ initial }: { initial: Material }) {
  const navigate = useNavigate();
  const [material, setMaterial] = useState(initial);
  const version = material.latest_version!;
  const locked = material.status === "published";
  const [title, setTitle] = useState(version.selected_title ?? material.title);
  const [text, setText] = useState(version.text);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const dirty = title !== (version.selected_title ?? "") || text !== version.text;
  useUnsavedChanges(dirty);
  const ready = isReadyToPublish(version);
  const check = version.fact_check;

  function applyMaterial(next: Material) {
    setMaterial(next);
    setTitle(next.latest_version?.selected_title ?? next.title);
    setText(next.latest_version?.text ?? "");
  }

  async function run(action: () => Promise<Material>, successText: string) {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      applyMaterial(await action());
      setMessage(successText);
      return true;
    } catch (err) {
      setError((err as Error).message);
      return false;
    } finally {
      setBusy(false);
    }
  }

  function save() {
    if (!title.trim() || !text.trim()) {
      setError("Заголовок и текст не могут быть пустыми");
      return;
    }
    void run(
      () => api.saveVersion(material.id, version.id, title.trim(), text.trim()),
      "Версия сохранена. Фактчек выполнен заново, заголовки обновлены.",
    );
  }

  async function regenerate(correction: string) {
    if (!material.input) return;
    if (dirty && !window.confirm("Несохранённые правки будут потеряны. Продолжить?")) return;
    setDialogOpen(false);
    await run(
      () => api.generate(material.id, version.id, {
        ...material.input!,
        corrections: [...material.input!.corrections, correction],
      }),
      "Создана новая версия публикации",
    );
  }

  async function copyPost() {
    try {
      await navigator.clipboard.writeText(`${title}\n\n${text}`);
      setError(null);
      setMessage("Заголовок и текст скопированы. Вставьте их в пост ВКонтакте");
    } catch {
      setError("Копирование не удалось. Выделите заголовок и текст в поле ниже вручную.");
    }
  }

  return (
    <section>
      <div className="page-header">
        <div>
          <h1>{material.title}</h1>
          <p className="meta">
            {SECTION_TITLES[material.publication_type]} · {SUBTYPE_LABELS[material.subtype] ?? material.subtype}
            {" "}· версия {version.number} · модель: {version.model || "—"}
          </p>
        </div>
        <StatusBadge status={material.status} />
      </div>

      <WorkflowSteps current={3} />

      {locked && <p className="alert alert-success">Новость опубликована. Редактирование закрыто, текст доступен для чтения.</p>}
      {material.status === "needs_revision" && (
        <p className="alert alert-warning">
          {STATUS_LABELS.needs_revision}: фактчек не пройден. Исправьте текст вручную или перегенерируйте публикацию.
        </p>
      )}
      {error && <p className="alert alert-error" role="alert">{error}</p>}
      {message && <p className="alert alert-success">{message}</p>}

      <div className="editor-grid">
        <aside className="panel stack">
          <h2>Факты</h2>
          {material.input?.facts.map((fact) => (
            <div className="fact-card fact-card-readonly" key={fact.id}>
              <h3>Факт #{fact.id}</h3>
              {Object.entries(fact.fields)
                .filter(([, value]) => value.trim())
                .map(([slot, value]) => (
                  <p key={slot} className="fact-line"><strong>{slot}:</strong> {value}</p>
                ))}
              {fact.evidence && <p className="fact-line fact-evidence">«{fact.evidence}»</p>}
              {fact.exact_values.length > 0 && (
                <p className="fact-line fact-exact">Точные значения: {fact.exact_values.join("; ")}</p>
              )}
            </div>
          ))}

          {material.input?.prompt_comment && (
            <>
              <h3>Комментарий для промпта</h3>
              <p className="pre">{material.input.prompt_comment}</p>
            </>
          )}

          {material.input && material.input.corrections.length > 0 && (
            <>
              <h3>Правки редактора</h3>
              <ol className="issue-list">
                {material.input.corrections.map((item, index) => <li key={`${item}-${index}`}>{item}</li>)}
              </ol>
            </>
          )}

          <button type="button" className="secondary" onClick={() => setDialogOpen(true)} disabled={busy || locked}>
            Перегенерировать
          </button>
        </aside>

        <div className="panel">
          <FactCheckStatus check={check} ready={ready} personalData={hasPersonalData(version)} />

          {version.title_variants.length > 0 && (
            <>
              <h2>Заголовок</h2>
              <div className="variants">
                {version.title_variants.map((variant) => (
                  <button
                    key={variant}
                    type="button"
                    className={`chip ${variant === title ? "active" : ""}`}
                    onClick={() => setTitle(variant)}
                    disabled={locked}
                  >
                    {variant}
                  </button>
                ))}
              </div>
              <label>
                Заголовок публикации
                <input value={title} maxLength={300} onChange={(event) => setTitle(event.target.value)} disabled={locked} />
              </label>
            </>
          )}

          <h2>Текст публикации</h2>
          <DocumentEditor value={text} onChange={setText} copyable={false} />

          {dirty && <p className="hint">Есть несохранённые изменения. Сохраните их как новую версию.</p>}
          <div className="actions">
            <button type="button" onClick={save} disabled={busy || !dirty || locked}>
              {busy ? "Проверяем…" : "Сохранить как новую версию"}
            </button>
          </div>
          {busy && (
            <div className="loading-row">
              <span className="spinner" aria-hidden="true" />
              <span>Фактчек и генерация заголовков. Это может занять несколько минут, не закрывайте страницу.</span>
            </div>
          )}

          <h2>Замечания автоматической проверки</h2>
          <WarningList warnings={version.warnings} />

          <h2>Готовый пост для ВК</h2>
          <PostPreview material={material} title={title} text={text} />
          {!material.photo_name && <p className="hint">Фото можно прикрепить на шаге «Публикация».</p>}
          <textarea className="copy-field" rows={8} readOnly value={`${title}\n\n${text}`} />
          <div className="actions">
            <button type="button" className="secondary" onClick={copyPost} disabled={busy}>
              Скопировать пост
            </button>
            <button
              type="button"
              onClick={() => navigate(`/materials/${material.id}/publish`)}
              disabled={busy || dirty || locked}
            >
              Далее: предпросмотр и публикация
            </button>
          </div>
          {!ready && !locked && (
            <p className="alert alert-warning">Фактчек не пройден. Публикацию можно добавить с предупреждением — специалист увидит статус проверки.</p>
          )}
        </div>
      </div>

      {dialogOpen && (
        <CorrectionDialog busy={busy} onCancel={() => setDialogOpen(false)} onSubmit={(correction) => void regenerate(correction)} />
      )}
    </section>
  );
}

function FactCheckStatus({ check, ready, personalData }: {
  check: FactCheck | null;
  ready: boolean;
  personalData: boolean;
}) {
  if (!check) return null;
  if (check.passed && !personalData) {
    return <p className="alert alert-success">Фактчек пройден: текст соответствует фактам и исходному тексту.</p>;
  }
  return (
    <div className="alert alert-error" role="alert">
      <strong>Фактчек не пройден</strong>
      {personalData && <div>В тексте найдены персональные данные. Удалите их.</div>}
      {check.issues.length > 0 && (
        <ul className="issue-list">
          {check.issues.map((issue, index) => <li key={`${issue}-${index}`}>{issue}</li>)}
        </ul>
      )}
      <div>Автоматических попыток доработки: {check.attempts}. {ready ? "" : "Публикацию пока нельзя добавить."}</div>
    </div>
  );
}
