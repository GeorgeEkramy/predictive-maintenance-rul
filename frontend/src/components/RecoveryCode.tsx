import { Copy, Download, KeyRound } from "lucide-react";
import { saveFile } from "../lib/api";
import { copyText } from "../lib/notify";
import { t } from "../i18n";
import { Button } from "./ui";

/** The one time a recovery code is on screen: make it easy to keep. */
export function RecoveryCode({ code, username }: { code: string; username: string }) {
  return (
    <div className="rounded-lg border-2 border-brand p-4">
      <h2 className="flex items-center gap-2 font-semibold">
        <KeyRound aria-hidden className="size-5 shrink-0 text-brand" />
        {t("Your recovery code")}
      </h2>
      <p className="mt-1 text-sm">{t("Keep it somewhere safe. It is the only way back in if you forget your password, and it is shown only now.")}</p>
      <p className="mt-3 font-mono text-lg font-semibold wrap-anywhere select-all" dir="ltr">{code}</p>
      <div className="mt-3 flex flex-wrap gap-2">
        <Button onClick={() => void copyText(code)}>
          <Copy aria-hidden className="size-4" /> {t("Copy")}
        </Button>
        <Button onClick={() => saveFile(new Blob([`Foresight\n${username}\n${code}\n`], { type: "text/plain" }), "foresight-recovery-code.txt")}>
          <Download aria-hidden className="size-4" /> {t("Download")}
        </Button>
      </div>
    </div>
  );
}
