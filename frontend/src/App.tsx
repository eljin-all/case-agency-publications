import { useEffect, useState } from "react";
import { createBrowserRouter, Link, NavLink, Navigate, Outlet, RouterProvider } from "react-router-dom";
import { api } from "./api";
import { MaterialsPage } from "./pages/MaterialsPage";
import { SourcePage } from "./pages/SourcePage";
import { FactsPage } from "./pages/FactsPage";
import { EditorPage } from "./pages/EditorPage";
import { PublishPage } from "./pages/PublishPage";
import { ReviewPage } from "./pages/ReviewPage";

function Layout() {
  const [mlInfo, setMlInfo] = useState("");

  useEffect(() => {
    api
      .mlHealth()
      .then((info) => setMlInfo(`${info.provider}: ${info.model}`))
      .catch(() => setMlInfo("ML-сервис недоступен"));
  }, []);

  return (
    <>
      <header className="topbar">
        <Link to="/materials" className="brand">
          <span className="brand-mark">
            <img src="/logo.jpg" alt="Герб Красноярского края" />
          </span>
          <span className="brand-text">
            <strong>Подготовка публикаций</strong>
            <small>Агентство по обеспечению деятельности мировых судей</small>
          </span>
        </Link>
        <nav className="nav">
          <NavLink to="/materials" end>
            Главная
          </NavLink>
        </nav>
        <span className="ml-info" title="Модель, которая формирует проекты">
          <span className="ml-dot" />
          {mlInfo || "Подключение..."}
        </span>
      </header>
      <div className="container">
        <Outlet />
      </div>
    </>
  );
}

const router = createBrowserRouter([{
  element: <Layout />,
  children: [
    { path: "/", element: <Navigate to="/materials" replace /> },
    { path: "/materials", element: <MaterialsPage /> },
    { path: "/materials/new", element: <SourcePage /> },
    { path: "/materials/:id", element: <EditorPage /> },
    { path: "/materials/:id/facts", element: <FactsPage /> },
    { path: "/materials/:id/publish", element: <PublishPage /> },
    { path: "/materials/:id/review", element: <ReviewPage /> },
    { path: "*", element: <p>Страница не найдена</p> },
  ],
}]);

export function App() {
  return <RouterProvider router={router} />;
}
