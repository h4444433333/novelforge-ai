'use client';

import { useEffect, useMemo, useState } from 'react';
import api from '@/lib/api';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Badge } from '@/components/ui/badge';
import { Loader2, Terminal, ChevronDown, ChevronUp, RefreshCw } from 'lucide-react';

type RuntimeLog = {
  ts: string;
  type: string;
  chapterId?: string;
  state?: string;
  msg?: string;
  result_summary?: string;
};

export function RuntimeConsole() {
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [keyword, setKeyword] = useState('');
  const [logs, setLogs] = useState<RuntimeLog[]>([]);
  const [path, setPath] = useState('');
  const [total, setTotal] = useState(0);

  const fetchLogs = async () => {
    try {
      setLoading(true);
      const res = await api.get('/scheduler/logs', {
        params: {
          limit: 300,
          keyword: keyword.trim() || undefined,
        },
      });
      setLogs(Array.isArray(res.data?.logs) ? res.data.logs : []);
      setPath(typeof res.data?.path === 'string' ? res.data.path : '');
      setTotal(typeof res.data?.total === 'number' ? res.data.total : 0);
    } catch (error) {
      setLogs([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!open) return;
    fetchLogs();
    const timer = setInterval(fetchLogs, 2000);
    return () => clearInterval(timer);
  }, [open, keyword]);

  const logLines = useMemo(() => {
    return logs.map((item) => {
      const parts = [
        item.ts || '',
        item.type || '',
        item.state || '',
        item.chapterId || '',
        item.msg || '',
        item.result_summary || '',
      ].filter(Boolean);
      return parts.join(' | ');
    });
  }, [logs]);

  return (
    <>
      <Button
        type="button"
        variant="default"
        className="fixed right-5 bottom-5 z-40 shadow-lg"
        onClick={() => setOpen((v) => !v)}
      >
        <Terminal className="h-4 w-4 mr-2" />
        运行控制台
        {open ? <ChevronDown className="h-4 w-4 ml-1" /> : <ChevronUp className="h-4 w-4 ml-1" />}
      </Button>

      <div
        className={`fixed left-0 right-0 bottom-0 z-30 bg-background border-t shadow-2xl transition-transform duration-300 ${
          open ? 'translate-y-0' : 'translate-y-full'
        }`}
      >
        <div className="mx-auto max-w-7xl px-4 py-3 space-y-3">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="secondary">实时日志</Badge>
            <Badge variant="outline">总计 {total}</Badge>
            <div className="ml-auto flex items-center gap-2">
              <Input
                value={keyword}
                onChange={(e) => setKeyword(e.target.value)}
                placeholder="筛选关键词（状态/章节/类型）"
                className="h-8 w-64"
              />
              <Button type="button" size="sm" variant="outline" onClick={fetchLogs} disabled={loading}>
                {loading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
                <span className="ml-1">刷新</span>
              </Button>
            </div>
          </div>
          <p className="text-xs text-muted-foreground truncate">{path}</p>
          <div className="h-[42vh] overflow-auto rounded-md border bg-black text-green-300 text-xs leading-6 p-3 font-mono">
            {logLines.length === 0 ? (
              <p className="text-green-500/80">暂无日志输出</p>
            ) : (
              logLines.map((line, idx) => (
                <p key={`${line}-${idx}`} className="whitespace-pre-wrap break-all">
                  {line}
                </p>
              ))
            )}
          </div>
        </div>
      </div>
    </>
  );
}
