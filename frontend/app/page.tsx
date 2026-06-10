'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import api from '@/lib/api';
import { Card, CardContent, CardHeader, CardTitle, CardDescription, CardFooter } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Layout } from '@/components/Layout';
import { SchedulerStatus } from '@/components/features/SchedulerStatus';
import { Trash2 } from 'lucide-react';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';

interface Novel {
  id: string;
  title: string;
  genre: string;
  total_chapters: number;
  status: string;
  created_at?: string;
}

function statusLabel(status: string) {
  if (status === 'completed') return '已完结';
  if (status === 'paused') return '已暂停';
  return '连载中';
}

export default function Dashboard() {
  const [novels, setNovels] = useState<Novel[]>([]);
  const [loading, setLoading] = useState(true);
  const [deleteTarget, setDeleteTarget] = useState<Novel | null>(null);
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    fetchNovels();
  }, []);

  const fetchNovels = async () => {
    try {
      const response = await api.get('/novels');
      // API returns an array of novels directly
      setNovels(Array.isArray(response.data) ? response.data : []);
    } catch (error) {
      console.error('获取小说列表失败:', error);
      setNovels([]);
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = (e: React.MouseEvent, novel: Novel) => {
    e.preventDefault();
    e.stopPropagation();
    setDeleteTarget(novel);
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await api.delete(`/novels/${deleteTarget.id}`);
      setNovels((prev) => prev.filter(n => n.id !== deleteTarget.id));
      setDeleteTarget(null);
    } catch (error) {
      console.error('删除小说失败:', error);
      alert('删除失败');
    } finally {
      setDeleting(false);
    }
  };

  return (
    <TooltipProvider>
      <Layout>
        <div className="flex justify-between items-center mb-8">
          <h1 className="text-3xl font-bold">工作台</h1>
          <div className="flex gap-4">
            <SchedulerStatus />
            <Link href="/novels/create">
              <Tooltip>
                <TooltipTrigger asChild>
                  <Button>创建新小说</Button>
                </TooltipTrigger>
                <TooltipContent>
                  <p>开始创建一本新小说</p>
                </TooltipContent>
              </Tooltip>
            </Link>
          </div>
        </div>

        {loading ? (
          <div>正在加载小说列表...</div>
        ) : novels.length === 0 ? (
          <div className="text-center py-12 border rounded-lg bg-muted/10">
            <p className="text-muted-foreground mb-4">暂无小说。</p>
            <Link href="/novels/create">
              <Button>创建你的第一部小说</Button>
            </Link>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {novels.map((novel) => (
              <Link key={novel.id} href={`/novels/${novel.id}`}>
                <Card className="hover:bg-muted/50 transition-colors cursor-pointer h-full flex flex-col justify-between">
                  <div>
                    <CardHeader>
                      <div className="flex justify-between items-start">
                        <CardTitle className="text-xl">{novel.title}</CardTitle>
                        <Badge variant="secondary">{novel.genre}</Badge>
                      </div>
                      <CardDescription>ID: {novel.id}</CardDescription>
                    </CardHeader>
                    <CardContent>
                      <div className="text-sm text-muted-foreground">
                        <p>状态: {statusLabel(novel.status)}</p>
                        <p>章节数: {novel.total_chapters}</p>
                      </div>
                    </CardContent>
                  </div>
                  <CardFooter className="flex justify-end pt-0 pb-4 px-6">
                    <Tooltip>
                      <TooltipTrigger asChild>
                        <Button 
                          variant="ghost" 
                          size="sm" 
                          className="text-destructive hover:text-destructive hover:bg-destructive/10"
                          onClick={(e) => handleDelete(e, novel)}
                          onMouseDown={(e) => {
                            e.preventDefault();
                            e.stopPropagation();
                          }}
                        >
                          <Trash2 className="h-4 w-4 mr-1" />
                          删除
                        </Button>
                      </TooltipTrigger>
                      <TooltipContent>
                        <p>永久删除该小说及其所有章节</p>
                      </TooltipContent>
                    </Tooltip>
                  </CardFooter>
                </Card>
              </Link>
            ))}
          </div>
        )}
        {deleteTarget && (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 px-4">
            <div className="w-full max-w-md rounded-lg bg-background shadow-xl border p-5">
              <h3 className="text-lg font-semibold">确认删除</h3>
              <p className="mt-2 text-sm text-muted-foreground">
                确定要删除《{deleteTarget.title}》吗？该小说及其章节将被永久删除，无法恢复。
              </p>
              <div className="mt-5 flex justify-end gap-2">
                <Button
                  variant="outline"
                  onClick={() => setDeleteTarget(null)}
                  disabled={deleting}
                >
                  取消
                </Button>
                <Button
                  variant="destructive"
                  onClick={confirmDelete}
                  disabled={deleting}
                >
                  {deleting ? '删除中...' : '确认删除'}
                </Button>
              </div>
            </div>
          </div>
        )}
      </Layout>
    </TooltipProvider>
  );
}
