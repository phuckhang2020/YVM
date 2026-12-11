import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router";
import { adminApi, errorMessage, unwrap, type Category, type Preview } from "../../api/client";
import { formatDuration } from "../../lib/format";
import { Badge, Button, CATEGORY_COLORS, Card, CategoryPicker, Field, PageTitle, inputClass, qualityLabel, useToast } from "./kit";
import { useI18n } from "../../i18n";

export default function AddVideos() {
  const { t } = useI18n();
  const navigate = useNavigate();
  const toast = useToast();
  const [url, setUrl] = useState("");
  const [preview, setPreview] = useState<Preview | null>(null);
  const [selected, setSelected] = useState<string[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [categoryIds, setCategoryIds] = useState<number[]>([]);
  const [quality, setQuality] = useState<number>(720);
  const [qualities, setQualities] = useState<number[]>([360, 480, 720, 1080]);
  const [newCategory, setNewCategory] = useState("");
  const [busy, setBusy] = useState<"" | "preview" | "download" | "category">("");
  const [error, setError] = useState<string>();

  useEffect(() => {
    adminApi.GET("/api/v1/admin/categories").then(unwrap).then(setCategories).catch(() => undefined);
    adminApi
      .GET("/api/v1/admin/settings")
      .then(unwrap)
      .then((s) => {
        setQuality(s.default_quality);
        setQualities(s.allowed_qualities);
      })
      .catch(() => undefined);
  }, []);

  const runPreview = async (e?: FormEvent) => {
    e?.preventDefault();
    if (!url.trim()) return;
    setBusy("preview");
    setError(undefined);
    setPreview(null);
    try {
      const p = unwrap(await adminApi.POST("/api/v1/admin/preview", { body: { url: url.trim() } }));
      setPreview(p);
      setSelected(p.items.filter((i) => !i.in_library || p.kind === "video").map((i) => i.youtube_id));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  const addCategory = async () => {
    const name = newCategory.trim();
    if (!name) return;
    setBusy("category");
    try {
      const c = unwrap(await adminApi.POST("/api/v1/admin/categories", {
          body: { name, sort_order: categories.length, color: CATEGORY_COLORS[categories.length % CATEGORY_COLORS.length] },
        }));
      setCategories((cs) => [...cs, c]);
      setCategoryIds((ids) => [...ids, c.id]);
      setNewCategory("");
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setBusy("");
    }
  };

  const download = async () => {
    if (selected.length === 0) return;
    setBusy("download");
    try {
      const jobs = unwrap(
        await adminApi.POST("/api/v1/admin/downloads", {
          body: {
            items: selected,
            category_ids: categoryIds,
            quality,
            titles: Object.fromEntries((preview?.items ?? []).map((i) => [i.youtube_id, i.title])),
          },
        }),
      );
      toast(t("add.queued", { n: jobs.length }));
      navigate("/admin/downloads");
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setBusy("");
    }
  };

  const toggle = (id: string) => setSelected((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]));
  const allIds = preview?.items.map((i) => i.youtube_id) ?? [];

  return (
    <>
      <PageTitle title={t("admin.addVideo")} />
      <Card>
        <form onSubmit={runPreview}>
          <Field label={t("add.link")} hint={t("add.linkHint")}>
            <div className="flex gap-2">
              <input
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                placeholder="https://www.youtube.com/watch?v=..."
                inputMode="url"
                autoCapitalize="off"
                autoCorrect="off"
                className={inputClass}
              />
              <Button type="submit" variant="primary" disabled={!url.trim() || busy === "preview"} className="shrink-0">
                {busy === "preview" ? t("add.reading") : t("add.preview")}
              </Button>
            </div>
          </Field>
        </form>
        {error && <p className="text-sm text-[#ff8589]">{error}</p>}
      </Card>

      {preview && (
        <>
          <Card className="mt-4">
            <div className="mb-3 flex items-start justify-between gap-3">
              <div className="min-w-0">
                <h2 className="line-clamp-2 font-semibold">{preview.kind === "playlist" ? t("add.playlist", { title: preview.title }) : t("add.video")}</h2>
                <p className="text-sm text-muted">
                  {t("add.selected", { n: selected.length, total: preview.items.length })}
                </p>
              </div>
              {preview.kind === "playlist" && (
                <button
                  className="shrink-0 rounded-lg bg-surface-2 px-3 py-1.5 text-sm font-medium hover:bg-line"
                  onClick={() => setSelected(selected.length === allIds.length ? [] : allIds)}
                >
                  {selected.length === allIds.length ? t("add.selectNone") : t("add.selectAll")}
                </button>
              )}
            </div>
            <ul className="max-h-[50vh] space-y-2 overflow-y-auto">
              {preview.items.map((item) => (
                <li key={item.youtube_id}>
                  <label className="flex cursor-pointer items-center gap-3 rounded-xl p-1.5 hover:bg-surface-2">
                    <input
                      type="checkbox"
                      checked={selected.includes(item.youtube_id)}
                      onChange={() => toggle(item.youtube_id)}
                      className="h-5 w-5 shrink-0 accent-[#e5484d]"
                    />
                    <div className="relative aspect-video w-28 shrink-0 overflow-hidden rounded-lg bg-surface-2 sm:w-36">
                      {item.thumbnail_url && <img src={item.thumbnail_url} alt="" loading="lazy" className="h-full w-full object-cover" />}
                      {item.duration_sec ? (
                        <span className="absolute bottom-1 right-1 rounded bg-black/80 px-1 text-[11px]">{formatDuration(item.duration_sec)}</span>
                      ) : null}
                    </div>
                    <div className="min-w-0">
                      <p className="line-clamp-2 text-sm font-medium">{item.title}</p>
                      <p className="mt-0.5 truncate text-xs text-muted">{item.channel_name}</p>
                      {item.in_library && (
                        <span className="mt-1 inline-block">
                          <Badge tone="green">{t("add.inLibrary")}</Badge>
                        </span>
                      )}
                    </div>
                  </label>
                </li>
              ))}
            </ul>
          </Card>

          <Card className="mt-4">
            <Field
              group
              label={t("common.categories")}
              hint={
                categoryIds.length === 0
                  ? t("add.noCategoryHint")
                  : t("add.categoryHint")
              }
            >
              <CategoryPicker categories={categories} value={categoryIds} onChange={setCategoryIds} />
            </Field>
            <div className="-mt-1 mb-4 flex gap-2">
              <input
                value={newCategory}
                onChange={(e) => setNewCategory(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && (e.preventDefault(), void addCategory())}
                placeholder={t("add.newCategory")}
                className={`${inputClass} py-2 text-sm`}
              />
              <Button onClick={addCategory} disabled={!newCategory.trim() || busy === "category"} className="shrink-0">
                {t("common.add")}
              </Button>
            </div>
            <Field label={t("add.quality")} hint={t("add.qualityHint")}>
              <select value={quality} onChange={(e) => setQuality(Number(e.target.value))} className={inputClass}>
                {qualities.map((q) => (
                  <option key={q} value={q}>
                    {qualityLabel(q)}
                  </option>
                ))}
              </select>
            </Field>
            <Button variant="primary" className="w-full py-3 text-base" disabled={selected.length === 0 || busy === "download"} onClick={download}>
              {busy === "download" ? t("add.adding") : t("add.download", { n: selected.length })}
            </Button>
          </Card>
        </>
      )}

      {!preview && (
        <p className="mt-6 text-sm text-muted">
          {t("add.tip")}{" "}
          <Link to="/admin/downloads" className="text-fg underline">
            {t("admin.downloads")}
          </Link>
        </p>
      )}
    </>
  );
}
