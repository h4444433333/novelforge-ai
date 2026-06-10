'use client';

import { useEffect, useState, use } from 'react';
import { useRouter } from 'next/navigation';
import api from '@/lib/api';
import { Layout } from '@/components/Layout';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Loader2, ArrowLeft, AlertCircle, RotateCw } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';

interface Chapter {
  id: string;
  title: string;
  state: string;
  content: string;
  outline?: string;
  feedback?: string;
  human_feedback?: string;
  review_highlights?: string[];
  word_count: number;
}

export default function ChapterDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const router = useRouter();
  const [chapter, setChapter] = useState<Chapter | null>(null);
  const [loading, setLoading] = useState(true);
  const [retrying, setRetrying] = useState(false);

  useEffect(() => {
    fetchChapter();
    const interval = setInterval(fetchChapter, 5000);
    return () => clearInterval(interval);
  }, [id]);

  const fetchChapter = async () => {
    try {
      const response = await api.get(`/chapters/${id}`);
      setChapter(response.data);
    } catch (error: unknown) {
      console.error('获取章节失败:', error);
      if (typeof error === 'object' && error && 'response' in error) {
        const response = (error as { response?: { status?: number } }).response;
        if (response?.status === 404) {
          setChapter(null);
        }
      }
    } finally {
      setLoading(false);
    }
  };

  const handleRetry = async () => {
    if (!chapter) return;
    setRetrying(true);
    try {
      await api.post(`/chapters/${chapter.id}/retry`);
      fetchChapter();
    } catch (error) {
      console.error('重试失败:', error);
    } finally {
      setRetrying(false);
    }
  };

  const canManualContinue = chapter && ['FAILED', 'failed', 'NEEDS_REVIEW', 'needs_review'].includes(chapter.state);
  const retryLabel = chapter && ['NEEDS_REVIEW', 'needs_review'].includes(chapter.state) ? '自动继续' : '重试';

  if (loading && !chapter) {
    return (
      <TooltipProvider>
        <Layout>
          <div className="flex justify-center py-20">
            <Loader2 className="h-8 w-8 animate-spin" />
          </div>
        </Layout>
      </TooltipProvider>
    );
  }

  if (!chapter) {
    return (
      <TooltipProvider>
        <Layout>
          <div className="flex flex-col items-center justify-center py-20 space-y-4">
            <div className="text-xl font-semibold text-muted-foreground">未找到该章节</div>
            <p className="text-sm text-muted-foreground">该章节可能已被删除或不存在。</p>
            <Button onClick={() => router.push('/')}>
              <ArrowLeft className="mr-2 h-4 w-4" />
              返回首页
            </Button>
          </div>
        </Layout>
      </TooltipProvider>
    );
  }

  return (
    <TooltipProvider>
      <Layout>
        <div className="mb-6">
          <Tooltip>
            <TooltipTrigger asChild>
              <Button variant="ghost" className="pl-0 hover:pl-2 transition-all" onClick={() => router.back()}>
                <ArrowLeft className="h-4 w-4 mr-2" />
                返回小说详情
              </Button>
            </TooltipTrigger>
            <TooltipContent>
              <p>返回上一页</p>
            </TooltipContent>
          </Tooltip>
        </div>

        <div className="flex justify-between items-start mb-8">
          <div>
            <h1 className="text-3xl font-bold mb-2">{chapter.title}</h1>
            <div className="flex gap-2 items-center">
              <Badge variant="outline">ID: {chapter.id}</Badge>
              <StatusBadge status={chapter.state} />
              <Badge variant="secondary">{chapter.word_count} 字</Badge>
              
              {canManualContinue && (
                <Button 
                  size="sm" 
                  variant="destructive" 
                  className="ml-2 h-6" 
                  onClick={handleRetry} 
                  disabled={retrying}
                >
                  {retrying ? <Loader2 className="h-3 w-3 animate-spin mr-1" /> : <RotateCw className="h-3 w-3 mr-1" />}
                  {retryLabel}
                </Button>
              )}
            </div>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 space-y-6">
            <Card>
              <CardHeader>
                <CardTitle>正文内容</CardTitle>
              </CardHeader>
              <CardContent className="prose dark:prose-invert max-w-none">
                {chapter.content ? (
                  <ReactMarkdown>{chapter.content}</ReactMarkdown>
                ) : (
                  <div className="text-muted-foreground italic text-center py-12">
                    正文尚未生成。
                  </div>
                )}
              </CardContent>
            </Card>
          </div>

          <div className="space-y-6">
            {chapter.review_highlights && chapter.review_highlights.length > 0 && (
              <Card className="border-red-200 bg-red-50 dark:bg-red-900/10">
                <CardHeader>
                  <CardTitle className="text-red-800 dark:text-red-200">问题提炼</CardTitle>
                </CardHeader>
                <CardContent className="text-sm text-red-800 dark:text-red-200 space-y-2">
                  {chapter.review_highlights.map((item, idx) => (
                    <div key={`${idx}-${item}`}>- {item}</div>
                  ))}
                </CardContent>
              </Card>
            )}

            {chapter.feedback && (
              <Card className="border-yellow-200 bg-yellow-50 dark:bg-yellow-900/10">
                <CardHeader>
                  <CardTitle className="text-yellow-800 dark:text-yellow-200 flex items-center">
                    <AlertCircle className="h-5 w-5 mr-2" />
                    评论员反馈
                  </CardTitle>
                </CardHeader>
                <CardContent className="text-sm text-yellow-800 dark:text-yellow-200">
                  <ReactMarkdown>{chapter.feedback}</ReactMarkdown>
                </CardContent>
              </Card>
            )}

            <Card>
              <CardHeader>
                <CardTitle>大纲</CardTitle>
              </CardHeader>
              <CardContent className="text-sm text-muted-foreground">
                {chapter.outline ? (
                  <ReactMarkdown>{chapter.outline}</ReactMarkdown>
                ) : (
                  <span className="italic">大纲待生成...</span>
                )}
              </CardContent>
            </Card>
          </div>
        </div>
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
