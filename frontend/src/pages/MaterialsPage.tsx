import { ReactNode, useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, Material } from "../api";
import { formatDateTime } from "../format";
import { StatusBadge } from "../components/StatusBadge";

export function MaterialsPage() {
  const [materials, setMaterials] = useState<Material[] | null>(null);
  const [archive, setArchive] = useState<Material[] | null>(null);
  const [query, setQuery] = useState("");
  const [busyId, setBusyId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const reload = useCallback(
    () => api.listMaterials().then(setMaterials).catch((err: Error) => setError(err.message)),
    [],
  );

  useEffect(() => {
    void reload();
  }, [reload]);

  useEffect(() => {
    let active = true;
    const timer = window.setTimeout(() => {
      api.listMaterials({ status: "published", q: query.trim() })
        .then((list) => { if (active) setArchive(list); })
        .catch((err: Error) => { if (active) setError(err.message); });
    }, 250);
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [query, materials]);

  async function runAction(material: Material, action: () => Promise<unknown>, successText: string) {
    setBusyId(material.id);
    setError(null);
    setMessage(null);
    try {
      await action();
      setMessage(successText);
      await reload();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusyId(null);
    }
  }

  function markPublished(material: Material) {
    const version = material.latest_version;
    if (!version) return;
    void runAction(material, () => api.publish(material.id, version.id), "Публикация отмечена как опубликованная");
  }

  function remove(material: Material) {
    if (!window.confirm(`Удалить материал «${material.title}» вместе с текстом и фото? Это действие нельзя отменить.`)) return;
    void runAction(material, () => api.remove(material.id), "Материал удалён");
  }

  const all = materials ?? [];
  const scheduled = all
    .filter((material) => material.status === "scheduled")
    .sort((a, b) => (a.publish_at ?? "").localeCompare(b.publish_at ?? ""));
  const ready = all.filter((material) => material.status === "ready");
  const drafts = all.filter((material) => material.status === "draft" || material.status === "needs_revision");
  const published = [...(archive ?? [])].sort((a, b) => (b.published_at ?? "").localeCompare(a.published_at ?? ""));

  function QueueActions({ material }: { material: Material }) {
    const busy = busyId === material.id;
    return (
      <>
        <button type="button" className="secondary" onClick={() => markPublished(material)} disabled={busy}>
          Опубликовать
        </button>
        <button type="button" className="secondary" onClick={() => remove(material)} disabled={busy}>
          Удалить
        </button>
      </>
    );
  }

  return (
    <section>
      <div className="page-header home-header">
        <div>
          <h1>Агентство мировых судей Красноярского края</h1>
          <p className="subtitle">Подготовка новостей для официальных информационных ресурсов</p>
        </div>
        <Link className="cta" to="/materials/new">Добавить новость</Link>
      </div>

      {error && <p className="alert alert-error" role="alert">{error}</p>}
      {message && <p className="alert alert-success">{message}</p>}

      <div className="home-grid">
        <section className="panel">
          <h2>Грядущие новости</h2>
          {materials === null ? (
            <p className="muted">Загрузка…</p>
          ) : scheduled.length === 0 ? (
            <p className="muted">Запланированных публикаций нет</p>
          ) : (
            <ul className="news-list">
              {scheduled.map((material) => (
                <MaterialRow key={material.id} material={material} meta={`Выйдет: ${formatDateTime(material.publish_at)}`} href={`/materials/${material.id}/review`}>
                  <QueueActions material={material} />
                </MaterialRow>
              ))}
            </ul>
          )}
        </section>

        <section className="panel">
          <h2>Готовые к публикации (ожидают подтверждения)</h2>
          {materials === null ? (
            <p className="muted">Загрузка…</p>
          ) : ready.length === 0 ? (
            <p className="muted">Готовых публикаций нет</p>
          ) : (
            <ul className="news-list">
              {ready.map((material) => (
                <MaterialRow key={material.id} material={material} meta={`Готово: ${formatDateTime(material.updated_at)}`} href={`/materials/${material.id}/review`}>
                  <QueueActions material={material} />
                </MaterialRow>
              ))}
            </ul>
          )}
        </section>
      </div>

      <section className="panel top-gap">
        <h2>Черновики</h2>
        {materials === null ? (
          <p className="muted">Загрузка…</p>
        ) : drafts.length === 0 ? (
          <p className="muted">Незавершённых материалов нет</p>
        ) : (
          <ul className="news-list">
            {drafts.map((material) => (
              <MaterialRow key={material.id} material={material} meta={`Изменён: ${formatDateTime(material.updated_at)}`}>
                <StatusBadge status={material.status} />
                <button type="button" className="secondary" onClick={() => remove(material)} disabled={busyId === material.id}>
                  Удалить
                </button>
              </MaterialRow>
            ))}
          </ul>
        )}
      </section>

      <section className="panel top-gap">
        <h2>Архив новостей</h2>
        <input
          type="search"
          className="search-input"
          placeholder="Поиск по опубликованным новостям"
          aria-label="Поиск по опубликованным новостям"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
        {archive === null ? (
          <p className="muted">Загрузка…</p>
        ) : published.length === 0 ? (
          <p className="muted">{query.trim() ? "По запросу ничего не найдено" : "Опубликованных новостей пока нет"}</p>
        ) : (
          <ul className="news-list">
            {published.map((material) => (
              <MaterialRow key={material.id} material={material} meta={`Опубликовано: ${formatDateTime(material.published_at)}`} href={`/materials/${material.id}/review`}>
                <button type="button" className="secondary" onClick={() => remove(material)} disabled={busyId === material.id}>
                  Удалить
                </button>
              </MaterialRow>
            ))}
          </ul>
        )}
      </section>
    </section>
  );
}

function MaterialRow({ material, meta, children, href }: { material: Material; meta: string; children?: ReactNode; href?: string }) {
  const target = href ?? (material.preparation ? `/materials/${material.id}/facts` : `/materials/${material.id}`);
  return (
    <li className="news-item">
      <div className="news-item-main">
        <Link to={target}>{material.title}</Link>
        <span className="meta">{meta}</span>
      </div>
      {children && <div className="news-item-actions">{children}</div>}
    </li>
  );
}
