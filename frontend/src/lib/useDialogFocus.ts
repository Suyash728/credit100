import { useEffect, type RefObject } from "react";

const FOCUSABLE = "a[href], button:not(:disabled), input:not(:disabled), textarea:not(:disabled)";

function makeBackgroundInert(dialog: HTMLElement) {
  const siblings: HTMLElement[] = [];
  for (
    let element: HTMLElement | null = dialog;
    element?.parentElement && element !== document.body;
    element = element.parentElement
  ) {
    for (const sibling of element.parentElement.children) {
      if (sibling instanceof HTMLElement && sibling !== element && !sibling.hasAttribute("inert")) {
        sibling.setAttribute("inert", "");
        siblings.push(sibling);
      }
    }
  }
  return () => {
    for (const sibling of siblings) sibling.removeAttribute("inert");
  };
}

export function useDialogFocus(
  open: boolean,
  dialogRef: RefObject<HTMLElement | null>,
  onClose: () => void,
  fallbackFocus?: string,
) {
  useEffect(() => {
    const dialog = dialogRef.current;
    if (!open || !dialog) return;
    const previous = document.activeElement;
    const restoreSiblings = makeBackgroundInert(dialog);
    const focusable = () => Array.from(dialog.querySelectorAll<HTMLElement>(FOCUSABLE));
    (dialog.querySelector<HTMLElement>("[data-initial-focus]") ?? focusable()[0])?.focus();

    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        event.preventDefault();
        onClose();
      }
      if (event.key !== "Tab") return;
      const items = focusable();
      const first = items[0];
      const last = items.at(-1);
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last?.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first?.focus();
      }
    }

    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      document.body.style.overflow = previousOverflow;
      restoreSiblings();
      if (previous instanceof HTMLElement && previous !== document.body && previous.isConnected) {
        previous.focus({ preventScroll: true });
      } else if (fallbackFocus) {
        document.querySelector<HTMLElement>(fallbackFocus)?.focus({ preventScroll: true });
      }
    };
  }, [open, dialogRef, onClose, fallbackFocus]);
}
