import { useEffect, useState } from "react";
import { Navigate, useNavigate, useParams } from "react-router-dom";
import {
  api,
  Fact,
  Material,
  Preparation,
  SectionInfo,
  SectionType,
  SECTION_TITLES,
} from "../api";
import { WorkflowSteps } from "../components/WorkflowSteps";
import { useUnsavedChanges } from "../useUnsavedChanges";
import { isVerbatim } from "../format";

function emptyFact(sections: SectionInfo[], sectionId: SectionType | null, id: number): Fact {
  const section = sections.find((item) => item.id === sectionId);
  const fields: Record<string, string> = {};
  for (const slot of section?.slots ?? []) fields[slot.name] = "";
  return { id, fields, evidence: "", exact_values: [] };
}

function firstSubtype(sections: SectionInfo[], sectionId: SectionType): string {
  return sections.find((item) => item.id === sectionId)?.subtypes[0]?.id ?? "";
}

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

  const [sections, setSections] = useState<SectionInfo[] | null>(null);
  const [version, setVersion] = useState(material.latest_version!.id);
  // Раздел не выбран заранее: пользователь выбирает его сам.
  const [sectionId, setSectionId] = useState<SectionType | null>(null);
  const [facts, setFacts] = useState<Fact[]>(initial.facts);
  const [promptComment, setPromptComment] = useState(initial.prompt_comment);
  const [busy, setBusy] = useState<"save" | "generate" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  useEffect(() => {
    api.sections().then((data) => setSections(data.sections)).catch(() => setSections(null));
  }, []);

  const section = sections?.find((item) => item.id === sectionId);
  const suggestedSection = initial.section;

  const snapshot = JSON.stringify({ sectionId, facts, promptComment });
  const [baseline, setBaseline] = useState(snapshot);
  const dirty = snapshot !== baseline;
  const allowNavigation = useUnsavedChanges(dirty);

  const notVerbatimEvidence = facts.filter(
    (fact) => fact.evidence.trim() && !isVerbatim(fact.evidence, sourceText),
  );

  function payload(): Preparation {
    const chosenSection = sectionId ?? suggestedSection;
    const subtype = initial.subtype && sections?.find((s) => s.id === chosenSection)?.subtypes.some((s) => s.id === initial.subtype)
      ? initial.subtype
      : firstSubtype(sections ?? [], chosenSection);
    return {
      section: chosenSection,
      subtype,
      source_text: sourceText,
      instruction: initial.instruction,
      prompt_comment: promptComment.trim(),
      facts,
    };
  }

  function updateFact(id: number, patch: Partial<Fact>) {
    setFacts((current) => current.map((fact) => (fact.id === id ? { ...fact, ...patch } : fact)));
  }

  function updateField(id: number, slot: string, value: string) {
    setFacts((current) =>
      current.map((fact) => (fact.id === id ? { ...fact, fields: { ...fact.fields, [slot]: value } } : fact)),
    );
  }

  function changeSection(next: SectionType) {
    setSectionId(next);
    setFacts((current) => {
      const sectionInfo = sections?.find((item) => item.id === next);
      const names = new Set(sectionInfo?.slots.map((slot) => slot.name) ?? []);
      return current.map((fact) => {
        const fields: Record<string, string> = {};
        for (const name of names) fields[name] = fact.fields[name] ?? "";
        return { ...fact, fields };
      });
    });
  }

  function addFact() {
    if (!sections || !sectionId) return;
    const maxId = facts.reduce((max, fact) => Math.max(max, fact.id), 0);
    setFacts([...facts, emptyFact(sections, sectionId, maxId + 1)]);
  }

  function removeFact(id: number) {
    setFacts((current) => current.filter((fact) => fact.id !== id));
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
    if (!sectionId) {
      setError("Выберите раздел");
      return;
    }
    if (!facts.length) {
      setError("Оставьте хотя бы один факт");
      return;
    }
    setBusy("generate");
    setError(null);
    setMessage(null);
    try {
      const savedVersion = await save();
      await api.generate(material.id, savedVersion, { ...payload(), corrections: [] });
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
          <p className="subtitle">Проверьте факты по слотам раздела. В публикацию попадёт только то, что останется в таблице.</p>
        </div>
      </div>

      <WorkflowSteps current={2} />

      <div className="editor-grid">
        <div className="panel stack">
          <div className="facts-head">
            <h2>Факты по слотам</h2>
            <button type="button" className="secondary" onClick={addFact} disabled={busy !== null || !sections || !sectionId}>
              Добавить факт
            </button>
          </div>
          {!sections && <p className="muted">Загрузка разделов…</p>}
          {facts.length === 0 && sections && <p className="muted">Фактов нет. Добавьте хотя бы один.</p>}
          {facts.map((fact) => (
            <div className="fact-card" key={fact.id}>
              <div className="fact-card-head">
                <h3>Факт #{fact.id}</h3>
                <button type="button" className="secondary" onClick={() => removeFact(fact.id)} disabled={busy !== null}>
                  Удалить факт
                </button>
              </div>
              {section?.slots.map((slot) => (
                <label className="fact-field" key={slot.name}>
                  <span>
                    {slot.name}
                    {slot.required && <em className="req-mark"> обяз.</em>}
                  </span>
                  <textarea
                    rows={2}
                    value={fact.fields[slot.name] ?? ""}
                    onChange={(event) => updateField(fact.id, slot.name, event.target.value)}
                    title={slot.description}
                  />
                  <small>{slot.description}</small>
                </label>
              ))}
              <label className="fact-field">
                <span>evidence</span>
                <textarea
                  rows={3}
                  value={fact.evidence}
                  onChange={(event) => updateFact(fact.id, { evidence: event.target.value })}
                  placeholder="Дословная цитата из исходника"
                />
              </label>
              <label className="fact-field">
                <span>exact_values</span>
                <textarea
                  rows={3}
                  value={fact.exact_values.join("\n")}
                  onChange={(event) =>
                    updateFact(fact.id, { exact_values: event.target.value.split("\n").map((v) => v.trim()).filter(Boolean) })
                  }
                  placeholder="Точные значения, каждое с новой строки: даты, числа, фамилии, должности, названия"
                />
              </label>
            </div>
          ))}

          {notVerbatimEvidence.length > 0 && (
            <div className="alert alert-warning">
              Эти цитаты не совпадают с исходным текстом дословно. Сверьте их:
              <ul className="issue-list">
                {notVerbatimEvidence.map((fact, index) => <li key={`${fact.id}-${index}`}>{fact.evidence}</li>)}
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
            Раздел
            <select value={sectionId ?? ""} onChange={(event) => changeSection(event.target.value as SectionType)}>
              <option value="" disabled>— выберите раздел —</option>
              {(Object.keys(SECTION_TITLES) as SectionType[]).map((id) => (
                <option key={id} value={id}>{SECTION_TITLES[id]}</option>
              ))}
            </select>
          </label>
          <p className="hint">
            Модель предложила: <strong>{SECTION_TITLES[suggestedSection]}</strong>. Выберите раздел, чтобы подтвердить или изменить его.
          </p>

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
            <button type="button" onClick={handleContinue} disabled={busy !== null || !sectionId || !facts.length}>
              {busy === "generate" ? "Формируем публикацию…" : "Продолжить"}
            </button>
          </div>
          {busy === "generate" && (
            <>
              <div className="loading-row">
                <span className="spinner" aria-hidden="true" />
                <span>Генерация текста, фактчек и заголовки. Это может занять несколько минут, не закрывайте страницу.</span>
              </div>
            </>
          )}
        </div>
      </div>
    </section>
  );
}
