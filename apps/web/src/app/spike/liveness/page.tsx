import { LivenessSpike } from "@/components/liveness-spike";
import { getTranslations } from "next-intl/server";

export default async function LivenessPage() {
  const t = await getTranslations("liveness");
  return (
    <main className="mx-auto flex w-full max-w-3xl flex-1 flex-col gap-4 px-6 py-10">
      <h1 className="text-2xl font-semibold tracking-tight">{t("title")}</h1>
      <LivenessSpike />
    </main>
  );
}
