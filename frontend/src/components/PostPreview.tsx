import { Material, photoUrl } from "../api";

export function PostPreview({ material, title, text }: { material: Material; title: string; text: string }) {
  return (
    <article className="post-preview">
      {material.photo_name && <img className="post-photo" src={photoUrl(material)} alt="Фото к публикации" />}
      <div className="post-body">
        <div className="post-title">{title}</div>
        <div className="pre post-text">{text}</div>
      </div>
    </article>
  );
}
