import { createContext, useCallback, useContext, useRef, useState, type ReactNode } from "react";
import { IconCheck } from "./icons";
import { Modal } from "./ui";

type Toast = { id: number; message: string; tone: "ok" | "error" };
type ConfirmOptions = { title: string; message: ReactNode; confirmLabel?: string; danger?: boolean };

const ToastCtx = createContext<(message: string, tone?: Toast["tone"]) => void>(() => {});
const ConfirmCtx = createContext<(opts: ConfirmOptions) => Promise<boolean>>(async () => false);

export const useToast = () => useContext(ToastCtx);
export const useConfirm = () => useContext(ConfirmCtx);

export function FeedbackProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const [confirm, setConfirm] = useState<ConfirmOptions | null>(null);
  const resolver = useRef<(v: boolean) => void>();
  const nextId = useRef(1);

  const toast = useCallback((message: string, tone: Toast["tone"] = "ok") => {
    const id = nextId.current++;
    setToasts((t) => [...t, { id, message, tone }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), tone === "error" ? 6000 : 3200);
  }, []);

  const ask = useCallback((opts: ConfirmOptions) => {
    setConfirm(opts);
    return new Promise<boolean>((resolve) => {
      resolver.current = resolve;
    });
  }, []);

  const close = (value: boolean) => {
    resolver.current?.(value);
    setConfirm(null);
  };

  return (
    <ToastCtx.Provider value={toast}>
      <ConfirmCtx.Provider value={ask}>
        {children}
        <Modal
          open={confirm !== null}
          onClose={() => close(false)}
          title={confirm?.title ?? ""}
          footer={
            <div className="flex justify-end gap-3">
              <button className="btn-secondary" onClick={() => close(false)}>
                Annuleren
              </button>
              <button className={confirm?.danger ? "btn-danger" : "btn-primary"} onClick={() => close(true)} autoFocus>
                {confirm?.confirmLabel ?? "Bevestigen"}
              </button>
            </div>
          }
        >
          <div className="text-[15px] leading-relaxed text-ink-soft">{confirm?.message}</div>
        </Modal>
        <div
          className="pointer-events-none fixed inset-x-0 bottom-24 z-[60] flex flex-col items-center gap-2 px-4 md:bottom-8"
          aria-live="polite"
        >
          {toasts.map((t) => (
            <div
              key={t.id}
              className={`pointer-events-auto flex items-center gap-2.5 rounded-2xl px-4 py-3 text-[15px] shadow-lift ${
                t.tone === "error" ? "bg-accent text-white" : "bg-ink text-paper"
              }`}
            >
              {t.tone === "ok" && <IconCheck width={18} height={18} />}
              {t.message}
            </div>
          ))}
        </div>
      </ConfirmCtx.Provider>
    </ToastCtx.Provider>
  );
}
