import { buttonVariants } from "@/components/ui/button";
import { getTranslations } from "next-intl/server";
import Link from "next/link";

export default async function HomePage() {
  const t = await getTranslations("home");
  const apiUrl = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
  const healthUrl = `${apiUrl.replace(/\/$/, "")}/api/v1/health`;

  return (
    <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col gap-6 px-6 py-16">
      <h1 className="text-3xl font-semibold tracking-tight">{t("title")}</h1>
      <p className="text-lg text-muted-foreground">{t("body")}</p>
      <Link href="/spike/liveness" className={buttonVariants({ size: "lg" })}>
        {t("livenessLink")}
      </Link>
      <p className="text-sm text-muted-foreground">
        {t("apiHealth", { url: healthUrl })}
      </p>
    </main>
  );
}
