import { useEffect, useState } from "react";
import { Navigate, useNavigate, useParams } from "react-router-dom";
import { api, Material, PUBLICATION_LABELS, PublicationType, Preparation } from "../api";
import { WorkflowSteps } from "../components/WorkflowSteps";
import { useUnsavedChanges } from "../useUnsavedChanges";
import { isVerbatim, parseFacts } from "../format";

export function FactsPage() {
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
  if (!material.preparation || !material.latest_version) {
    return <Navigate to={`/materials/${materialId}`} replace />;
  }
  return <FactsEditor key={materialId} material={material} />;
}

function FactsEditor({ material }: { material: Material }) {
  const navigate = useNavigate();
  const initial = material.preparation!;
  const sourceText = initial.source_text;
  const [version, setVersion] = useState(material.latest_version!.id);
  const [publicationType, setPublicationType] = useState<PublicationType>(initial.publication_type);
  const [factsText, setFactsText] = useState(initial.facts.join("\n"));
  const [promptComment, setPromptComment] = useState(initial.prompt_comment);
  const [busy, setBusy] = useState<"save" | "generate" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const facts = parseFacts(factsText);
  const snapshot = JSON.stringify({ publicationType, factsText, promptComment });
  const [baseline, setBaseline] = useState(snapshot);
  const dirty = snapshot !== baseline;
  const allowNavigation = useUnsavedChanges(dirty);
  const notVerbatim = facts.filter((fact) => !isVerbatim(fact, sourceText));

  function payload(): Preparation {
    return { publication_type: publicationType, source_text: sourceText, prompt_comment: promptComment.trim(), facts };
  }

  async function save(): Promise<number> {
    const saved = await api.updatePreparation(material.id, version, payload());
    const savedVersion = saved.latest_version!.id;
    setVersion(savedVersion);
    setBaseline(snapshot);
    return savedVersion;
  }

  async function handleSave() {
    if (!facts.length) {
      setError("Оставьте хотя бы один факт");
      return;
    }
    setBusy("save");
    setError(null);
    setMessage(null);
    try {
      await save();
      setMessage("Изменения сохранены");
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(null);
    }
  }

  async function handleContinue() {
    if (!facts.length) {
      setError("Оставьте хотя бы один факт");
      return;
    }
    setBusy("generate");
    setError(null);
    setMessage(null);
    try {
      const savedVersion = await save();
      await api.regenerate(material.id, savedVersion, { ...payload(), corrections: [] });
      allowNavigation();
      navigate(`/materials/${material.id}`);
    } catch (err) {
      setError((err as Error).message);
      setBusy(null);
    }
  }

  return (
    <section>
      <div className="page-header">
        <div>
          <h1>{material.title}</h1>
          <p className="subtitle">Проверьте факты: каждый пункт должен соответствовать исходному тексту.</p>
        </div>
      </div>

      <WorkflowSteps current={2} />

      <div className="editor-grid">
        <div className="panel stack">
          <label>
            Факты (каждый с новой строки)
            <textarea
              rows={12}
              value={factsText}
              onChange={(event) => setFactsText(event.target.value)}
              placeholder="Факт 1&#10;Факт 2"
            />
          </label>
          <p className="hint">
            Удалите лишнее, исправьте формулировки. В публикацию попадёт только то, что осталось в списке.
          </p>

          {notVerbatim.length > 0 && (
            <div className="alert alert-warning">
              Эти факты не совпадают с исходным текстом дословно. Сверьте их:
              <ul className="issue-list">
                {notVerbatim.map((fact, index) => <li key={`${fact}-${index}`}>{fact}</li>)}
              </ul>
            </div>
          )}

          <details className="source-details">
            <summary>Исходный текст для сверки</summary>
            <p className="pre source-text">{sourceText}</p>
          </details>
        </div>

        <div className="panel stack">
          <label>
            Тип публикации
            <select value={publicationType} onChange={(event) => setPublicationType(event.target.value as PublicationType)}>
              {(Object.keys(PUBLICATION_LABELS) as PublicationType[]).map((type) => (
                <option key={type} value={type}>{PUBLICATION_LABELS[type]}</option>
              ))}
            </select>
          </label>
          <p className="hint">Тип предложен системой по тексту. Измените его, если выбран неверно.</p>

          <label>
            Комментарий для промпта (необязательно)
            <textarea
              rows={4}
              maxLength={1000}
              value={promptComment}
              onChange={(event) => setPromptComment(event.target.value)}
              placeholder="Например: подчеркнуть практическую пользу обучения"
            />
          </label>

          {error && <p className="alert alert-error" role="alert">{error}</p>}
          {message && <p className="alert alert-success">{message}</p>}

          <div className="actions">
            <button type="button" className="secondary" onClick={handleSave} disabled={busy !== null || !dirty}>
              {busy === "save" ? "Сохраняем…" : "Сохранить изменения"}
            </button>
            <button type="button" onClick={handleContinue} disabled={busy !== null || !facts.length}>
              {busy === "generate" ? "Формируем публикацию…" : "Продолжить"}
            </button>
          </div>
          {busy === "generate" && (
            <p className="hint">Генерация и фактчек могут занять несколько минут. Не закрывайте страницу.</p>
          )}
        </div>
      </div>
    </section>
  );
}
