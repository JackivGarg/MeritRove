import { beforeEach, describe, expect, it, vi } from "vitest";
import { api, clearSharedSessionCache } from "./client";

class MemoryStorage implements Storage {
  private values = new Map<string, string>();
  get length() { return this.values.size; }
  clear() { this.values.clear(); }
  getItem(key: string) { return this.values.get(key) ?? null; }
  key(index: number) { return [...this.values.keys()][index] ?? null; }
  removeItem(key: string) { this.values.delete(key); }
  setItem(key: string, value: string) { this.values.set(key, value); }
}

describe("authenticated session cache", () => {
  beforeEach(() => {
    Object.defineProperty(globalThis, "sessionStorage", { value: new MemoryStorage(), configurable: true });
    clearSharedSessionCache();
    vi.restoreAllMocks();
  });

  it("does not reuse a response that completes after an account transition", async () => {
    let finishOldRequest!: () => void;
    const fetchMock = vi.fn()
      .mockImplementationOnce(() => new Promise<Response>((resolve) => {
        finishOldRequest = () => resolve(jsonResponse({ posts: [{ id: 111, title: "account-a-private" }] }));
      }))
      .mockResolvedValueOnce(jsonResponse({ posts: [{ id: 222, title: "account-b-private" }] }));
    vi.stubGlobal("fetch", fetchMock);

    const oldRequest = api.communityBookmarks("account-a-token");
    clearSharedSessionCache();
    finishOldRequest();
    await oldRequest;

    const accountBResult = await api.communityBookmarks("account-b-token");
    expect(accountBResult.posts[0]?.title).toBe("account-b-private");
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });
});

function jsonResponse(value: unknown) {
  return new Response(JSON.stringify(value), {
    status: 200,
    headers: { "Content-Type": "application/json" },
  });
}
