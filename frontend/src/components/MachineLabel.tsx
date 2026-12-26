/** A printable label for a machine: its name and a code that opens its history on a phone. */
import { Printer } from "lucide-react";
import qrcode from "qrcode-generator";
import { createPortal } from "react-dom";
import { t } from "../i18n";
import { Button, Card } from "./ui";

export function MachineLabel({ name }: { name: string }) {
  const code = qrcode(0, "M"); // the smallest size that fits
  code.addData(`${location.origin}/machine?name=${encodeURIComponent(name)}`);
  code.make();
  const size = code.getModuleCount();
  let path = "";
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) if (code.isDark(y, x)) path += `M${x} ${y}h1v1h-1z`;

  // Black on white in both themes, with the quiet margin that scanners need.
  const label = (
    <div className="w-fit bg-white p-2 text-center text-black">
      <svg viewBox={`-4 -4 ${size + 8} ${size + 8}`} className="size-48" role="img" aria-label={t("Code that opens the history of {name}", { name })}>
        <path d={path} fill="#000" />
      </svg>
      <p className="max-w-48 font-semibold wrap-anywhere">
        <bdi>{name}</bdi>
      </p>
    </div>
  );

  return (
    <Card title={t("Label for this machine")} hint={t("Stick it on the machine. Scanning it with a phone camera opens this page.")}>
      {label}
      <Button onClick={() => window.print()} className="mt-3">
        <Printer aria-hidden className="size-4" />
        {t("Print the label")}
      </Button>
      {/* What gets printed: the label alone, on one page (see index.css). */}
      {createPortal(<div className="print-only hidden print:block">{label}</div>, document.body)}
    </Card>
  );
}
