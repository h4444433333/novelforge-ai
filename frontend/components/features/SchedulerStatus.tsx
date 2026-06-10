'use client';

import { useState, useEffect } from 'react';
import api from '@/lib/api';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Loader2, Play, Square } from 'lucide-react';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';

export function SchedulerStatus() {
  const [running, setRunning] = useState(false);
  const [loading, setLoading] = useState(false);
  const [overview, setOverview] = useState<{
    queue_total: number;
    active_tasks: number;
    waiting_tasks: number;
    failed_tasks: number;
    recoverable_failed_tasks: number;
    blocked_failed_tasks: number;
    needs_review_tasks: number;
    top_failed_reason?: string;
    top_failed_chapter_id?: string;
    recovering_hint: string;
    paused_hint: string;
    review_hint?: string;
  } | null>(null);

  const fetchStatus = async () => {
    try {
      const [statusRes, overviewRes] = await Promise.all([
        api.get('/scheduler/status'),
        api.get('/scheduler/overview'),
      ]);
      setRunning(Boolean(statusRes.data.running));
      setOverview(overviewRes.data || null);
    } catch (error) {
      console.error('获取调度器状态失败', error);
    }
  };

  useEffect(() => {
    fetchStatus();
    const interval = setInterval(fetchStatus, 5000);
    return () => clearInterval(interval);
  }, []);

  const toggleScheduler = async () => {
    setLoading(true);
    try {
      if (running) {
        await api.post('/scheduler/stop');
      } else {
        await api.post('/scheduler/start');
      }
      await fetchStatus();
    } catch (error) {
      console.error('切换调度器状态失败', error);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex items-center gap-2">
        <Badge variant={running ? "default" : "destructive"} className="h-8 px-3">
          调度器: {running ? "运行中" : "已停止"}
        </Badge>
        {overview ? (
          <>
            <Badge variant="secondary">活跃 {overview.active_tasks}</Badge>
            <Badge variant="outline">排队 {overview.waiting_tasks}</Badge>
            <Badge variant={overview.failed_tasks > 0 ? "destructive" : "secondary"}>
              失败 {overview.failed_tasks}
            </Badge>
            {overview.recoverable_failed_tasks > 0 && running && (
              <Badge variant="default">自动恢复中 {overview.recoverable_failed_tasks}</Badge>
            )}
            {overview.blocked_failed_tasks > 0 && (
              <Badge variant="destructive">需人工处理 {overview.blocked_failed_tasks}</Badge>
            )}
            {overview.needs_review_tasks > 0 && (
              <Badge variant="destructive">待自动恢复 {overview.needs_review_tasks}</Badge>
            )}
          </>
        ) : null}
        <TooltipProvider>
          <Tooltip>
            <TooltipTrigger asChild>
              <Button
                variant="outline"
                size="icon"
                onClick={toggleScheduler}
                disabled={loading}
              >
                {loading ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : running ? (
                  <Square className="h-4 w-4 fill-current" />
                ) : (
                  <Play className="h-4 w-4 fill-current" />
                )}
              </Button>
            </TooltipTrigger>
            <TooltipContent>
              <p>{running ? "停止总调度器（暂停所有小说的自动写作流程）" : "启动总调度器（开始处理所有小说的写作任务）"}</p>
            </TooltipContent>
          </Tooltip>
        </TooltipProvider>
      </div>
      {overview?.recovering_hint && (
        <p className="text-xs text-emerald-600">{overview.recovering_hint}</p>
      )}
      {overview?.paused_hint && (
        <p className="text-xs text-amber-600">{overview.paused_hint}</p>
      )}
      {overview?.review_hint && (
        <p className="text-xs text-orange-600">{overview.review_hint}</p>
      )}
      {overview?.top_failed_reason && (
        <p className="text-xs text-destructive">
          最近失败原因（{overview.top_failed_chapter_id || '未知章节'}）：{overview.top_failed_reason}
        </p>
      )}
    </div>
  );
}
