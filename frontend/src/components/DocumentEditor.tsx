import { ClipboardEvent, useEffect, useRef, useState } from "react";

interface DocumentEditorProps {
  value: string;
  onChange: (text: string) => void;
  placeholder?: string;
  hint?: string;
  copyable?: boolean;
  compact?: boolean;
  limit?: number;
}

function escapeHtml(text: string): string {
  return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

export function textToHtml(text: string): string {
  const paragraphs = text
    .split(/\n\s*\n/)
    .map((paragraph) => paragraph.trim())
    .filter(Boolean);
  return paragraphs.map((paragraph) => `<p>${escapeHtml(paragraph).replace(/\n/g, "<br>")}</p>`).join("");
}

export function htmlToText(root: HTMLElement): string {
  const blocks: string[] = [];
  root.childNodes.forEach((node) => {
    if (!(node instanceof HTMLElement)) {
      const text = node.textContent?.trim();
      if (text) blocks.push(text);
      return;
    }
    if (node.tagName === "UL" || node.tagName === "OL") {
      const lines = Array.from(node.children).map((item, index) => {
        const text = (item as HTMLElement).innerText.trim();
        return node.tagName === "OL" ? `${index + 1}. ${text}` : `— ${text}`;
      });
      if (lines.length) blocks.push(lines.join("\n"));
      return;
    }
    const text = node.innerText.trim();
    if (text) blocks.push(text);
  });
  return blocks.join("\n\n");
}

export function DocumentEditor({
  value,
  onChange,
  placeholder = "",
  hint = "Текст сохранится без форматирования: так он публикуется в ВКонтакте",
  copyable = true,
  compact = false,
  limit,
}: DocumentEditorProps) {
  const sheetRef = useRef<HTMLDivElement>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    const sheet = sheetRef.current;
    if (sheet && htmlToText(sheet) !== value) {
      sheet.innerHTML = textToHtml(value);
    }
  }, [value]);

  function emitChange() {
    if (sheetRef.current) onChange(htmlToText(sheetRef.current));
  }

  function runCommand(name: string) {
    sheetRef.current?.focus();
    document.execCommand(name, false);
    emitChange();
  }

  function handlePaste(event: ClipboardEvent<HTMLDivElement>) {
    event.preventDefault();
    document.execCommand("insertText", false, event.clipboardData.getData("text/plain"));
    emitChange();
  }

  async function copyText() {
    await navigator.clipboard.writeText(value);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 2000);
  }

  const words = value.split(/\s+/).filter(Boolean).length;
  const paragraphs = value.split(/\n\s*\n/).filter((paragraph) => paragraph.trim()).length;
  const overLimit = limit !== undefined && value.length > limit;

  return (
    <div className="doc">
      <div className="ribbon" role="toolbar" aria-label="Панель редактирования">
        <RibbonButton label="Отменить" icon="↶" onClick={() => runCommand("undo")} />
        <RibbonButton label="Повторить" icon="↷" onClick={() => runCommand("redo")} />
        <span className="ribbon-sep" aria-hidden="true" />
        <RibbonButton label="Маркированный список" icon="•" onClick={() => runCommand("insertUnorderedList")} />
        <RibbonButton label="Нумерованный список" icon="1." onClick={() => runCommand("insertOrderedList")} />
        <span className="ribbon-sep" aria-hidden="true" />
        <span className="ribbon-hint">{hint}</span>
      </div>

      <div className="doc-canvas">
        <div
          ref={sheetRef}
          className={`doc-sheet ${compact ? "doc-sheet-compact" : ""}`}
          data-placeholder={placeholder}
          role="textbox"
          aria-multiline="true"
          aria-label={placeholder || "Текст публикации"}
          contentEditable
          suppressContentEditableWarning
          spellCheck
          lang="ru"
          onInput={emitChange}
          onPaste={handlePaste}
        />
      </div>

      <div className="doc-status">
        <span>Абзацев: {paragraphs}</span>
        <span>Слов: {words}</span>
        <span className={overLimit ? "doc-limit-over" : ""}>
          Символов: {value.length}
          {limit !== undefined && ` из ${limit}`}
        </span>
        {copyable && (
          <button type="button" className="ribbon-btn accent" onClick={copyText}>
            {copied ? "Скопировано" : "Копировать текст"}
          </button>
        )}
      </div>
    </div>
  );
}

function RibbonButton({ label, icon, onClick }: { label: string; icon: string; onClick: () => void }) {
  return (
    <button
      type="button"
      className="ribbon-btn"
      title={label}
      aria-label={label}
      onMouseDown={(event) => event.preventDefault()}
      onClick={onClick}
    >
      <span aria-hidden="true">{icon}</span>
      {label}
    </button>
  );
}
