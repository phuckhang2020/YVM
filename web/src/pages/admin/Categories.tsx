import { useEffect, useState, type FormEvent } from "react";
import { adminApi, errorMessage, unwrap, type Category } from "../../api/client";
import { Modal, Spinner } from "../../components/ui";
import { useAsync } from "../../lib/useAsync";
import { Button, CATEGORY_COLORS, Card, ConfirmDialog, Field, PageTitle, inputClass, useToast } from "./kit";

export default function Categories() {
  const toast = useToast();
  const data = useAsync(async () => unwrap(await adminApi.GET("/api/v1/admin/categories")), []);
  const [list, setList] = useState<Category[]>([]);
  const [editing, setEditing] = useState<Category | "new" | null>(null);
  const [deleting, setDeleting] = useState<Category | null>(null);

  useEffect(() => {
    if (data.data) setList(data.data);
  }, [data.data]);

  /** Swap with the neighbour and save both positions. */
  const move = async (index: number, dir: -1 | 1) => {
    const other = index + dir;
    if (other < 0 || other >= list.length) return;
    const next = [...list];
    [next[index], next[other]] = [next[other], next[index]];
    setList(next);
    try {
      await Promise.all(
        next.map((c, i) =>
          c.sort_order === i
            ? Promise.resolve()
            : adminApi
                .PATCH("/api/v1/admin/categories/{category_id}", { params: { path: { category_id: c.id } }, body: { sort_order: i } })
                .then(unwrap),
        ),
      );
      setList(next.map((c, i) => ({ ...c, sort_order: i })));
    } catch (err) {
      toast(errorMessage(err), "error");
      data.reload();
    }
  };

  const confirmDelete = async () => {
    if (!deleting) return;
    try {
      const r = await adminApi.DELETE("/api/v1/admin/categories/{category_id}", { params: { path: { category_id: deleting.id } } });
      if (!r.response.ok) unwrap(r);
      setList((l) => l.filter((c) => c.id !== deleting.id));
      toast("Đã xóa danh mục");
    } catch (err) {
      toast(errorMessage(err), "error");
    } finally {
      setDeleting(null);
    }
  };

  return (
    <>
      <PageTitle title="Danh mục" action={<Button variant="primary" onClick={() => setEditing("new")}>+ Danh mục</Button>} />
      <p className="mb-4 text-sm text-muted">
        Thứ tự ở đây là thứ tự các hàng trên trang chủ. Hồ sơ của con chỉ thấy danh mục được gán trong mục Hồ sơ.
      </p>
      {data.loading && !data.data ? (
        <Spinner />
      ) : list.length === 0 ? (
        <Card className="text-center text-sm text-muted">Chưa có danh mục. Bấm “+ Danh mục” để tạo.</Card>
      ) : (
        <ul className="space-y-2">
          {list.map((c, i) => (
            <li key={c.id}>
              <Card className="flex items-center gap-3 !p-3">
                <div className="flex flex-col">
                  <button onClick={() => move(i, -1)} disabled={i === 0} className="px-2 text-muted hover:text-fg disabled:opacity-20" aria-label="Lên">
                    ▲
                  </button>
                  <button onClick={() => move(i, 1)} disabled={i === list.length - 1} className="px-2 text-muted hover:text-fg disabled:opacity-20" aria-label="Xuống">
                    ▼
                  </button>
                </div>
                <span className="h-4 w-4 shrink-0 rounded-full" style={{ background: c.color ?? "#8d8d8d" }} />
                <div className="min-w-0 flex-1">
                  <p className="truncate font-semibold">{c.name}</p>
                  <p className="text-xs text-muted">{c.video_count} video</p>
                </div>
                <Button className="!px-3 !py-1.5" onClick={() => setEditing(c)}>
                  Sửa
                </Button>
                <Button className="!px-3 !py-1.5" variant="ghost" onClick={() => setDeleting(c)}>
                  Xóa
                </Button>
              </Card>
            </li>
          ))}
        </ul>
      )}

      <CategoryForm
        target={editing}
        nextOrder={list.length}
        onClose={() => setEditing(null)}
        onSaved={(c, isNew) => {
          setList((l) => (isNew ? [...l, c] : l.map((x) => (x.id === c.id ? c : x))));
          setEditing(null);
          toast(isNew ? "Đã tạo danh mục" : "Đã lưu");
        }}
      />
      <ConfirmDialog
        open={!!deleting}
        title="Xóa danh mục?"
        message={
          <>
            Danh mục “{deleting?.name}” sẽ bị xóa. {deleting?.video_count ?? 0} video trong đó vẫn còn trong thư viện, chỉ mất danh mục
            này; video không còn danh mục nào thì chỉ hồ sơ “Xem tất cả” mới thấy.
          </>
        }
        confirmLabel="Xóa"
        onConfirm={confirmDelete}
        onClose={() => setDeleting(null)}
      />
    </>
  );
}

function CategoryForm({
  target,
  nextOrder,
  onClose,
  onSaved,
}: {
  target: Category | "new" | null;
  nextOrder: number;
  onClose: () => void;
  onSaved: (c: Category, isNew: boolean) => void;
}) {
  const isNew = target === "new";
  const [name, setName] = useState("");
  const [color, setColor] = useState(CATEGORY_COLORS[0]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();

  useEffect(() => {
    if (!target) return;
    setName(target === "new" ? "" : target.name);
    setColor(target === "new" ? CATEGORY_COLORS[nextOrder % CATEGORY_COLORS.length] : (target.color ?? CATEGORY_COLORS[0]));
    setError(undefined);
  }, [target, nextOrder]);

  const save = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      const saved =
        target === "new"
          ? unwrap(await adminApi.POST("/api/v1/admin/categories", { body: { name: name.trim(), color, sort_order: nextOrder } }))
          : unwrap(
              await adminApi.PATCH("/api/v1/admin/categories/{category_id}", {
                params: { path: { category_id: (target as Category).id } },
                body: { name: name.trim(), color },
              }),
            );
      onSaved(saved, isNew);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal open={!!target} onClose={onClose} title={isNew ? "Danh mục mới" : "Sửa danh mục"}>
      <form onSubmit={save}>
        <Field label="Tên">
          <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Ví dụ: Hoạt hình" className={inputClass} autoFocus required />
        </Field>
        <Field label="Màu" group>
          <div className="flex flex-wrap gap-2">
            {CATEGORY_COLORS.map((c) => (
              <button
                key={c}
                type="button"
                onClick={() => setColor(c)}
                aria-label={`Màu ${c}`}
                aria-pressed={color === c}
                className={`h-9 w-9 rounded-full ring-offset-2 ring-offset-surface ${color === c ? "ring-2 ring-fg" : ""}`}
                style={{ background: c }}
              />
            ))}
          </div>
        </Field>
        {error && <p className="mb-3 text-sm text-[#ff8589]">{error}</p>}
        <Button type="submit" variant="primary" className="w-full" disabled={busy || !name.trim()}>
          {isNew ? "Tạo" : "Lưu"}
        </Button>
      </form>
    </Modal>
  );
}
