'use client';

import { useEffect, useState, use } from 'react';
import Link from 'next/link';
import api from '@/lib/api';
import { Layout } from '@/components/Layout';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Loader2, Plus, RefreshCw, Play, Pause, Download } from 'lucide-react';
import { SchedulerStatus } from '@/components/features/SchedulerStatus';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import { KnowledgeGraphViewer } from '@/components/features/KnowledgeGraphViewer';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { ArtifactsViewer } from '@/components/features/ArtifactsViewer';
import { FinalAuditDiffViewer } from '@/components/features/FinalAuditDiffViewer';

interface Chapter {
  id: string;
  title: string;
  state: string;
  word_count: number;
}

interface Novel {
  id: string;
  title: string;
  genre: string;
  total_chapters: number;
  status: string;
}

export default function NovelDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [novel, setNovel] = useState<Novel | null>(null);
  const [chapters, setChapters] = useState<Chapter[]>([]);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [refreshToken, setRefreshToken] = useState(0);
  const [refreshing, setRefreshing] = useState(false);

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, 5000); // Poll for updates
    return () => clearInterval(interval);
  }, [id]);

  const fetchData = async () => {
    try {
      const novelsRes = await api.get('/novels');
      // API returns array directly
      const foundNovel = Array.isArray(novelsRes.data) 
        ? novelsRes.data.find((n: Novel) => n.id === id)
        : null;
      setNovel(foundNovel || null);

      const chaptersRes = await api.get(`/novels/${id}/chapters`); 
      setChapters(chaptersRes.data.chapters);

    } catch (error) {
      console.error('获取数据失败:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleCreateChapter = async () => {
    setGenerating(true);
    try {
      const nextChapterNum = chapters.length + 1;
      await api.post(`/novels/${id}/chapters`, {
        title: `第 ${nextChapterNum} 章`,
        content: "", // Initial content empty
      });
      fetchData();
    } catch (error) {
      console.error('创建章节失败:', error);
    } finally {
      setGenerating(false);
    }
  };

  const toggleNovelStatus = async () => {
    if (!novel) return;
    setLoading(true);
    try {
      if (novel.status === "paused") {
        await api.post(`/novels/${id}/resume`);
      } else {
        await api.post(`/novels/${id}/pause`);
      }
      fetchData();
    } catch (error) {
      console.error('切换小说状态失败:', error);
    } finally {
      setLoading(false);
    }
  };

  const handleRefreshAll = async () => {
    setRefreshing(true);
    await fetchData();
    setRefreshToken((prev) => prev + 1);
    setRefreshing(false);
  };

  const handleDownloadNovel = () => {
    if (!novel) return;
    const base = api.defaults.baseURL || '';
    const downloadUrl = `${base}/novels/${novel.id}/export?format=txt`;
    window.open(downloadUrl, '_blank');
  };

  if (loading && !novel) {
    return (
      <Layout>
        <div className="flex justify-center py-20">
          <Loader2 className="h-8 w-8 animate-spin" />
        </div>
      </Layout>
    );
  }

  if (!novel) {
    return (
      <Layout>
        <div className="text-center py-20">未找到该小说</div>
      </Layout>
    );
  }

  return (
    <TooltipProvider>
      <Layout>
        <div className="flex justify-between items-start mb-8">
          <div>
            <h1 className="text-3xl font-bold mb-2">{novel.title}</h1>
            <div className="flex gap-2">
              <Badge variant="secondary">{novel.genre}</Badge>
              <Badge variant={novel.status === "paused" ? "destructive" : novel.status === "completed" ? "default" : "secondary"}>
                {novel.status === "paused" ? "已暂停" : novel.status === "completed" ? "已完结" : "连载中"}
              </Badge>
            </div>
          </div>
          <div className="flex gap-4 items-center">
            <SchedulerStatus />
            <Tooltip>
              <TooltipTrigger asChild>
                <Button onClick={handleDownloadNovel} variant="outline" size="icon">
                  <Download className="h-4 w-4" />
                </Button>
              </TooltipTrigger>
              <TooltipContent>
                <p>下载整本小说</p>
              </TooltipContent>
            </Tooltip>
            <Tooltip>
              <TooltipTrigger asChild>
                <Button onClick={toggleNovelStatus} variant="outline" size="icon" disabled={novel.status === "completed"}>
                  {novel.status === "paused" ? <Play className="h-4 w-4" /> : <Pause className="h-4 w-4" />}
                </Button>
              </TooltipTrigger>
              <TooltipContent>
                <p>{novel.status === "completed" ? "已完结，无需切换" : novel.status === "paused" ? "恢复连载" : "暂停连载"}</p>
              </TooltipContent>
            </Tooltip>

            <Tooltip>
              <TooltipTrigger asChild>
                <Button onClick={handleRefreshAll} variant="ghost" size="icon" disabled={refreshing}>
                  <RefreshCw className={`h-4 w-4 ${refreshing ? "animate-spin" : ""}`} />
                </Button>
              </TooltipTrigger>
              <TooltipContent>
                <p>刷新页面数据</p>
              </TooltipContent>
            </Tooltip>
            
            <Tooltip>
              <TooltipTrigger asChild>
                <Button onClick={handleCreateChapter} disabled={generating || novel.status === "completed"}>
                  {generating ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4 mr-2" />}
                  添加章节
                </Button>
              </TooltipTrigger>
              <TooltipContent>
                <p>{novel.status === "completed" ? "小说已完结" : "手动添加一个新章节"}</p>
              </TooltipContent>
            </Tooltip>
          </div>
        </div>

        <Tabs defaultValue="chapters" className="w-full">
          <TabsList className="mb-4">
            <TabsTrigger value="chapters">章节列表</TabsTrigger>
            <TabsTrigger value="graph">知识图谱</TabsTrigger>
            <TabsTrigger value="artifacts">设定集</TabsTrigger>
            <TabsTrigger value="final_audit">最终审核</TabsTrigger>
          </TabsList>
          
          <TabsContent value="chapters">
            <div className="grid gap-4">
              {chapters.length === 0 ? (
                <Card className="bg-muted/10 border-dashed">
                  <CardContent className="flex flex-col items-center justify-center py-12 text-muted-foreground">
                    <p>暂无章节。</p>
                    <Button variant="link" onClick={handleCreateChapter}>创建第一章</Button>
                  </CardContent>
                </Card>
              ) : (
                chapters.map((chapter) => (
                  <Link key={chapter.id} href={`/chapters/${chapter.id}`}>
                    <Card className="hover:bg-muted/50 transition-colors">
                      <CardContent className="flex justify-between items-center p-4">
                        <div>
                          <h3 className="font-semibold text-lg">{chapter.title}</h3>
                          <p className="text-sm text-muted-foreground">字数: {chapter.word_count}</p>
                        </div>
                        <div className="flex items-center gap-4">
                          <StatusBadge status={chapter.state} />
                        </div>
                      </CardContent>
                    </Card>
                  </Link>
                ))
              )}
            </div>
          </TabsContent>
          
          <TabsContent value="graph">
            <KnowledgeGraphViewer novelId={id} refreshToken={refreshToken} />
          </TabsContent>
          
          <TabsContent value="artifacts">
            <ArtifactsViewer novelId={id} refreshToken={refreshToken} />
          </TabsContent>
          <TabsContent value="final_audit">
            <FinalAuditDiffViewer novelId={id} refreshToken={refreshToken} />
          </TabsContent>
        </Tabs>

      </Layout>
    </TooltipProvider>
  );
}

function StatusBadge({ status }: { status: string }) {
  const variants: Record<string, "default" | "secondary" | "destructive" | "outline"> = {
    completed: "default",
    failed: "destructive",
    needs_review: "destructive",
    drafting: "secondary",
    outlining: "secondary",
    logic_verifying: "secondary",
    compliance_reviewing: "secondary",
    reviewing: "secondary",
    pending: "outline",
    COMPLETED: "default",
    FAILED: "destructive",
    NEEDS_REVIEW: "destructive",
    DRAFTING: "secondary",
    OUTLINING: "secondary",
    LOGIC_VERIFYING: "secondary",
    COMPLIANCE_REVIEWING: "secondary",
    REVIEWING: "secondary",
    PENDING: "outline",
  };
  
  const statusMap: Record<string, string> = {
    pending: "待处理",
    outlining: "生成大纲中",
    critiquing_plan: "大纲评审中",
    drafting: "撰写正文中",
    critiquing_draft: "正文评审中",
    logic_verifying: "逻辑校验中",
    compliance_reviewing: "合规审查中",
    reviewing: "终审润色中",
    completed: "已完成",
    failed: "失败",
    needs_review: "待人工确认",
    PENDING: "待处理",
    OUTLINING: "生成大纲中",
    CRITIQUING_PLAN: "大纲评审中",
    DRAFTING: "撰写正文中",
    CRITIQUING_DRAFT: "正文评审中",
    LOGIC_VERIFYING: "逻辑校验中",
    COMPLIANCE_REVIEWING: "合规审查中",
    REVIEWING: "终审润色中",
    COMPLETED: "已完成",
    FAILED: "失败",
    NEEDS_REVIEW: "待人工确认",
  };

  return <Badge variant={variants[status] || "outline"}>{statusMap[status] || status}</Badge>;
}
