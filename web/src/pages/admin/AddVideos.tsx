import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router";
import { adminApi, errorMessage, unwrap, type Category, type Preview } from "../../api/client";
import { formatDuration } from "../../lib/format";
import { Badge, Button, CATEGORY_COLORS, Card, CategoryPicker, Field, PageTitle, QUALITY_LABELS, inputClass, useToast } from "./kit";

export default function AddVideos() {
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
      toast(`Đã thêm ${jobs.length} video vào hàng đợi tải`);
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
      <PageTitle title="Thêm video" />
      <Card>
        <form onSubmit={runPreview}>
          <Field label="Link YouTube" hint="Dán link một video, hoặc link trang playlist để chọn từng video trong đó.">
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
                {busy === "preview" ? "Đang đọc..." : "Xem trước"}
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
                <h2 className="line-clamp-2 font-semibold">{preview.kind === "playlist" ? `Playlist: ${preview.title}` : "Video"}</h2>
                <p className="text-sm text-muted">
                  Đã chọn {selected.length}/{preview.items.length}
                </p>
              </div>
              {preview.kind === "playlist" && (
                <button
                  className="shrink-0 rounded-lg bg-surface-2 px-3 py-1.5 text-sm font-medium hover:bg-line"
                  onClick={() => setSelected(selected.length === allIds.length ? [] : allIds)}
                >
                  {selected.length === allIds.length ? "Bỏ chọn hết" : "Chọn hết"}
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
                          <Badge tone="green">Đã có trong thư viện</Badge>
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
              label="Danh mục"
              hint={
                categoryIds.length === 0
                  ? "Chưa chọn danh mục: chỉ hồ sơ bật \"Xem tất cả danh mục\" mới thấy video này."
                  : "Video đã có trong thư viện sẽ được gán thêm các danh mục này, không tải lại."
              }
            >
              <CategoryPicker categories={categories} value={categoryIds} onChange={setCategoryIds} />
            </Field>
            <div className="-mt-1 mb-4 flex gap-2">
              <input
                value={newCategory}
                onChange={(e) => setNewCategory(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && (e.preventDefault(), void addCategory())}
                placeholder="Tạo danh mục mới"
                className={`${inputClass} py-2 text-sm`}
              />
              <Button onClick={addCategory} disabled={!newCategory.trim() || busy === "category"} className="shrink-0">
                Thêm
              </Button>
            </div>
            <Field label="Chất lượng" hint="Video gốc thấp hơn thì tự lấy mức cao nhất có sẵn.">
              <select value={quality} onChange={(e) => setQuality(Number(e.target.value))} className={inputClass}>
                {qualities.map((q) => (
                  <option key={q} value={q}>
                    {QUALITY_LABELS[q] ?? `${q}p`}
                  </option>
                ))}
              </select>
            </Field>
            <Button variant="primary" className="w-full py-3 text-base" disabled={selected.length === 0 || busy === "download"} onClick={download}>
              {busy === "download" ? "Đang thêm..." : `Tải ${selected.length} video`}
            </Button>
          </Card>
        </>
      )}

      {!preview && (
        <p className="mt-6 text-sm text-muted">
          Mẹo: trên iPhone, mở video trong app YouTube, bấm Chia sẻ rồi Sao chép liên kết, sau đó dán vào đây. Các video đã thêm nằm
          trong <Link to="/admin/downloads" className="text-fg underline">Hàng đợi tải</Link>.
        </p>
      )}
    </>
  );
}
