'use client';

import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import api from '@/lib/api';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Loader2, PlayCircle, RefreshCw, Columns2 } from 'lucide-react';

interface IssueItem {
  issue_id: string;
  title: string;
  type: string;
  severity: string;
  chapter_ids: string[];
  evidence: string;
  rewrite_hint: string;
  status?: string;
  attempts?: number;
  block_reason?: string;
}

interface ChapterSnapshot {
  title: string;
  content: string;
}

interface FinalAuditReport {
  novel_id: string;
  novel_title: string;
  generated_at: string;
  apply_fixes: boolean;
  summary: string;
  quality_score_before: number;
  risk_summary: string;
  issues_total: number;
  issues_fixed: number;
  issues_blocked: number;
  issues_deferred: number;
  issues: IssueItem[];
  changed_chapter_ids: string[];
  before_snapshot: Record<string, ChapterSnapshot>;
  after_snapshot: Record<string, ChapterSnapshot>;
}

type DiffRowType = 'equal' | 'remove' | 'add' | 'modify';

interface DiffRow {
  type: DiffRowType;
  leftLineNumber?: number;
  rightLineNumber?: number;
  leftText: string;
  rightText: string;
}

function issueStatusBadge(status?: string) {
  if (status === 'fixed') return <Badge>已修复</Badge>;
  if (status === 'blocked') return <Badge variant="destructive">阻塞</Badge>;
  if (status === 'deferred') return <Badge variant="secondary">延后</Badge>;
  return <Badge variant="outline">待处理</Badge>;
}

function findNextMatch(
  beforeLines: string[],
  afterLines: string[],
  i: number,
  j: number,
  lookahead: number
): [number, number] | null {
  let best: [number, number] | null = null;
  let bestScore = Number.MAX_SAFE_INTEGER;
  const iMax = Math.min(beforeLines.length, i + lookahead);
  const jMax = Math.min(afterLines.length, j + lookahead);
  for (let ii = i; ii < iMax; ii++) {
    for (let jj = j; jj < jMax; jj++) {
      if (beforeLines[ii] !== afterLines[jj]) continue;
      const score = (ii - i) + (jj - j);
      if (score < bestScore) {
        bestScore = score;
        best = [ii, jj];
        if (score === 0) return best;
      }
    }
  }
  return best;
}

function buildLineDiff(beforeText: string, afterText: string): DiffRow[] {
  const beforeLines = (beforeText || '').split('\n');
  const afterLines = (afterText || '').split('\n');
  const rows: DiffRow[] = [];
  let i = 0;
  let j = 0;
  let leftNo = 1;
  let rightNo = 1;

  while (i < beforeLines.length || j < afterLines.length) {
    if (i >= beforeLines.length) {
      rows.push({
        type: 'add',
        leftText: '',
        rightText: afterLines[j],
        rightLineNumber: rightNo++
      });
      j++;
      continue;
    }
    if (j >= afterLines.length) {
      rows.push({
        type: 'remove',
        leftText: beforeLines[i],
        rightText: '',
        leftLineNumber: leftNo++
      });
      i++;
      continue;
    }
    if (beforeLines[i] === afterLines[j]) {
      rows.push({
        type: 'equal',
        leftText: beforeLines[i],
        rightText: afterLines[j],
        leftLineNumber: leftNo++,
        rightLineNumber: rightNo++
      });
      i++;
      j++;
      continue;
    }
    const hit = findNextMatch(beforeLines, afterLines, i, j, 28);
    if (!hit) {
      rows.push({
        type: 'modify',
        leftText: beforeLines[i],
        rightText: afterLines[j],
        leftLineNumber: leftNo++,
        rightLineNumber: rightNo++
      });
      i++;
      j++;
      continue;
    }
    const [nextI, nextJ] = hit;
    const leftChunk = beforeLines.slice(i, nextI);
    const rightChunk = afterLines.slice(j, nextJ);
    const maxLen = Math.max(leftChunk.length, rightChunk.length);
    for (let k = 0; k < maxLen; k++) {
      const left = leftChunk[k];
      const right = rightChunk[k];
      if (left !== undefined && right !== undefined) {
        rows.push({
          type: 'modify',
          leftText: left,
          rightText: right,
          leftLineNumber: leftNo++,
          rightLineNumber: rightNo++
        });
      } else if (left !== undefined) {
        rows.push({
          type: 'remove',
          leftText: left,
          rightText: '',
          leftLineNumber: leftNo++
        });
      } else if (right !== undefined) {
        rows.push({
          type: 'add',
          leftText: '',
          rightText: right,
          rightLineNumber: rightNo++
        });
      }
    }
    i = nextI;
    j = nextJ;
  }
  return rows;
}

function splitChangedText(left: string, right: string) {
  let start = 0;
  const minLen = Math.min(left.length, right.length);
  while (start < minLen && left[start] === right[start]) start++;
  let leftEnd = left.length - 1;
  let rightEnd = right.length - 1;
  while (leftEnd >= start && rightEnd >= start && left[leftEnd] === right[rightEnd]) {
    leftEnd--;
    rightEnd--;
  }
  return {
    leftPrefix: left.slice(0, start),
    leftDiff: left.slice(start, leftEnd + 1),
    leftSuffix: left.slice(leftEnd + 1),
    rightPrefix: right.slice(0, start),
    rightDiff: right.slice(start, rightEnd + 1),
    rightSuffix: right.slice(rightEnd + 1)
  };
}

export function FinalAuditDiffViewer({ novelId, refreshToken = 0 }: { novelId: string; refreshToken?: number }) {
  const [report, setReport] = useState<FinalAuditReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [selectedChapterId, setSelectedChapterId] = useState<string>('');
  const leftPaneRef = useRef<HTMLDivElement | null>(null);
  const rightPaneRef = useRef<HTMLDivElement | null>(null);
  const syncLockRef = useRef<'left' | 'right' | null>(null);

  const fetchLatest = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.get(`/novels/${novelId}/final-audit/latest`);
      setReport(res.data);
      const changed = Object.keys((res.data?.after_snapshot || {})).filter(
        (id) => (res.data?.before_snapshot?.[id]?.content || '') !== (res.data?.after_snapshot?.[id]?.content || '')
      );
      if (changed.length > 0) {
        setSelectedChapterId(changed[0]);
      } else {
        const all = Object.keys(res.data?.after_snapshot || {});
        setSelectedChapterId(all[0] || '');
      }
    } catch {
      setReport(null);
    } finally {
      setLoading(false);
    }
  }, [novelId]);

  useEffect(() => {
    fetchLatest();
  }, [fetchLatest, refreshToken]);

  const handleRunAudit = async () => {
    setRunning(true);
    try {
      await api.post(`/novels/${novelId}/final-audit?apply_fixes=true&max_issue_attempts=2&heuristic_only=true`);
      await fetchLatest();
    } finally {
      setRunning(false);
    }
  };

  const chapterOptions = useMemo(() => {
    if (!report) return [];
    return Object.keys(report.after_snapshot || {}).map((id) => ({
      id,
      title: report.after_snapshot[id]?.title || id,
      changed: (report.before_snapshot?.[id]?.content || '') !== (report.after_snapshot?.[id]?.content || '')
    }));
  }, [report]);

  const beforeText = selectedChapterId ? report?.before_snapshot?.[selectedChapterId]?.content || '' : '';
  const afterText = selectedChapterId ? report?.after_snapshot?.[selectedChapterId]?.content || '' : '';
  const diffRows = useMemo(() => buildLineDiff(beforeText, afterText), [beforeText, afterText]);
  const diffStats = useMemo(() => {
    const add = diffRows.filter((x) => x.type === 'add').length;
    const remove = diffRows.filter((x) => x.type === 'remove').length;
    const modify = diffRows.filter((x) => x.type === 'modify').length;
    return { add, remove, modify };
  }, [diffRows]);

  const syncScroll = (source: 'left' | 'right') => {
    const sourcePane = source === 'left' ? leftPaneRef.current : rightPaneRef.current;
    const targetPane = source === 'left' ? rightPaneRef.current : leftPaneRef.current;
    if (!sourcePane || !targetPane) return;
    if (syncLockRef.current && syncLockRef.current !== source) return;
    syncLockRef.current = source;
    targetPane.scrollTop = sourcePane.scrollTop;
    requestAnimationFrame(() => {
      syncLockRef.current = null;
    });
  };

  const renderLeftLine = (row: DiffRow, idx: number) => {
    if (row.type === 'modify') {
      const seg = splitChangedText(row.leftText, row.rightText);
      return (
        <div key={`l-${idx}`} className="grid grid-cols-[56px_1fr] border-b border-border/50">
          <div className="text-[11px] text-muted-foreground/90 px-2 py-1.5 text-right bg-muted/30">
            {row.leftLineNumber ?? ''}
          </div>
          <div className="px-3 py-1.5 font-mono text-xs whitespace-pre-wrap break-words leading-6 bg-amber-500/10">
            {seg.leftPrefix}
            {seg.leftDiff ? <span className="bg-amber-500/35">{seg.leftDiff}</span> : null}
            {seg.leftSuffix}
          </div>
        </div>
      );
    }
    const className =
      row.type === 'remove'
        ? 'bg-red-500/12'
        : row.type === 'equal'
          ? 'bg-transparent'
          : 'bg-muted/10';
    return (
      <div key={`l-${idx}`} className="grid grid-cols-[56px_1fr] border-b border-border/50">
        <div className="text-[11px] text-muted-foreground/90 px-2 py-1.5 text-right bg-muted/30">
          {row.leftLineNumber ?? ''}
        </div>
        <div className={`px-3 py-1.5 font-mono text-xs whitespace-pre-wrap break-words leading-6 ${className}`}>
          {row.leftText || ' '}
        </div>
      </div>
    );
  };

  const renderRightLine = (row: DiffRow, idx: number) => {
    if (row.type === 'modify') {
      const seg = splitChangedText(row.leftText, row.rightText);
      return (
        <div key={`r-${idx}`} className="grid grid-cols-[56px_1fr] border-b border-border/50">
          <div className="text-[11px] text-muted-foreground/90 px-2 py-1.5 text-right bg-muted/30">
            {row.rightLineNumber ?? ''}
          </div>
          <div className="px-3 py-1.5 font-mono text-xs whitespace-pre-wrap break-words leading-6 bg-amber-500/10">
            {seg.rightPrefix}
            {seg.rightDiff ? <span className="bg-amber-500/35">{seg.rightDiff}</span> : null}
            {seg.rightSuffix}
          </div>
        </div>
      );
    }
    const className =
      row.type === 'add'
        ? 'bg-emerald-500/12'
        : row.type === 'equal'
          ? 'bg-transparent'
          : 'bg-muted/10';
    return (
      <div key={`r-${idx}`} className="grid grid-cols-[56px_1fr] border-b border-border/50">
        <div className="text-[11px] text-muted-foreground/90 px-2 py-1.5 text-right bg-muted/30">
          {row.rightLineNumber ?? ''}
        </div>
        <div className={`px-3 py-1.5 font-mono text-xs whitespace-pre-wrap break-words leading-6 ${className}`}>
          {row.rightText || ' '}
        </div>
      </div>
    );
  };

  if (loading) {
    return (
      <div className="flex justify-center py-16">
        <Loader2 className="h-8 w-8 animate-spin" />
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex gap-2">
        <Button onClick={handleRunAudit} disabled={running}>
          {running ? <Loader2 className="h-4 w-4 mr-2 animate-spin" /> : <PlayCircle className="h-4 w-4 mr-2" />}
          执行最终审核
        </Button>
        <Button onClick={fetchLatest} variant="outline" disabled={loading || running}>
          <RefreshCw className="h-4 w-4 mr-2" />
          刷新报告
        </Button>
      </div>

      {!report ? (
        <Card>
          <CardHeader>
            <CardTitle>尚无最终审核报告</CardTitle>
          </CardHeader>
          <CardContent className="text-sm text-muted-foreground">点击“执行最终审核”生成第一份全书报告与修复结果。</CardContent>
        </Card>
      ) : (
        <Tabs defaultValue="summary" className="w-full">
          <TabsList className="mb-4">
            <TabsTrigger value="summary">审核摘要</TabsTrigger>
            <TabsTrigger value="issues">修复清单</TabsTrigger>
            <TabsTrigger value="diff">前后对比</TabsTrigger>
          </TabsList>

          <TabsContent value="summary">
            <Card>
              <CardHeader>
                <CardTitle>{report.novel_title} · 最终审核报告</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3 text-sm">
                <div className="flex gap-2 flex-wrap">
                  <Badge variant="outline">总问题 {report.issues_total}</Badge>
                  <Badge>已修复 {report.issues_fixed}</Badge>
                  <Badge variant="destructive">阻塞 {report.issues_blocked}</Badge>
                  <Badge variant="secondary">延后 {report.issues_deferred}</Badge>
                  <Badge variant="outline">修改章节 {report.changed_chapter_ids?.length || 0}</Badge>
                </div>
                <div className="text-muted-foreground">审核时间：{report.generated_at}</div>
                <div>{report.summary || '无摘要'}</div>
                <div className="text-muted-foreground">{report.risk_summary || '无风险总结'}</div>
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="issues">
            <Card>
              <CardHeader>
                <CardTitle>修复清单</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                {(report.issues || []).length === 0 ? (
                  <div className="text-sm text-muted-foreground">未发现问题。</div>
                ) : (
                  report.issues.map((issue) => (
                    <div key={issue.issue_id} className="rounded-md border p-3 space-y-2">
                      <div className="flex items-center justify-between gap-2">
                        <div className="font-medium">{issue.title}</div>
                        {issueStatusBadge(issue.status)}
                      </div>
                      <div className="text-xs text-muted-foreground">
                        类型：{issue.type} · 严重度：{issue.severity} · 章节：{(issue.chapter_ids || []).join(', ') || '-'}
                      </div>
                      <div className="text-sm">{issue.evidence}</div>
                      <div className="text-sm text-muted-foreground">修复建议：{issue.rewrite_hint}</div>
                    </div>
                  ))
                )}
              </CardContent>
            </Card>
          </TabsContent>

          <TabsContent value="diff">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Columns2 className="h-4 w-4" />
                  审核前后版本对比
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="flex flex-wrap gap-2">
                  {chapterOptions.map((item) => (
                    <Button
                      key={item.id}
                      size="sm"
                      variant={selectedChapterId === item.id ? 'default' : 'outline'}
                      onClick={() => setSelectedChapterId(item.id)}
                    >
                      {item.title}
                      {item.changed ? ' · 已修改' : ''}
                    </Button>
                  ))}
                </div>
                <div className="flex gap-2 flex-wrap text-xs">
                  <Badge variant="outline">新增 {diffStats.add}</Badge>
                  <Badge variant="outline">删除 {diffStats.remove}</Badge>
                  <Badge variant="outline">修改 {diffStats.modify}</Badge>
                </div>
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                  <div className="rounded-md border overflow-hidden">
                    <div className="px-3 py-2 border-b bg-red-500/10 text-sm font-medium">审核前（删除项高亮）</div>
                    <div
                      ref={leftPaneRef}
                      onScroll={() => syncScroll('left')}
                      className="max-h-[620px] overflow-auto"
                    >
                      {diffRows.length === 0 ? (
                        <div className="p-3 text-sm text-muted-foreground">无内容</div>
                      ) : (
                        diffRows.map((row, idx) => renderLeftLine(row, idx))
                      )}
                    </div>
                  </div>
                  <div className="rounded-md border overflow-hidden">
                    <div className="px-3 py-2 border-b bg-emerald-500/10 text-sm font-medium">审核后（新增项高亮）</div>
                    <div
                      ref={rightPaneRef}
                      onScroll={() => syncScroll('right')}
                      className="max-h-[620px] overflow-auto"
                    >
                      {diffRows.length === 0 ? (
                        <div className="p-3 text-sm text-muted-foreground">无内容</div>
                      ) : (
                        diffRows.map((row, idx) => renderRightLine(row, idx))
                      )}
                    </div>
                  </div>
                </div>
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      )}
    </div>
  );
}
