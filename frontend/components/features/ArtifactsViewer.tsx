'use client';

import { useEffect, useState } from 'react';
import api from '@/lib/api';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Loader2, FileText, Globe, Users } from 'lucide-react';

interface ArtifactsData {
  market_report?: unknown;
  world_setting?: unknown;
  characters?: unknown;
  error?: string;
}

export function ArtifactsViewer({ novelId, refreshToken = 0 }: { novelId: string; refreshToken?: number }) {
  const [data, setData] = useState<ArtifactsData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchArtifacts();
    const interval = setInterval(fetchArtifacts, 10000);
    return () => clearInterval(interval);
  }, [novelId, refreshToken]);

  const fetchArtifacts = async () => {
    try {
      const res = await api.get(`/novels/${novelId}/artifacts`);
      setData(res.data);
    } catch (error) {
      console.error('Failed to fetch artifacts:', error);
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="flex justify-center py-20">
        <Loader2 className="h-8 w-8 animate-spin" />
      </div>
    );
  }

  if (!data) {
    return <div className="text-center py-10">暂无设定集数据</div>;
  }
  if (data.error) {
    return <div className="text-center py-10 text-red-500">设定集加载失败：{data.error}</div>;
  }

  return (
    <Tabs defaultValue="market" className="w-full">
      <TabsList className="mb-4">
        <TabsTrigger value="market" className="flex gap-2">
          <FileText className="h-4 w-4" /> 市场调研
        </TabsTrigger>
        <TabsTrigger value="world" className="flex gap-2">
          <Globe className="h-4 w-4" /> 世界观设定
        </TabsTrigger>
        <TabsTrigger value="characters" className="flex gap-2">
          <Users className="h-4 w-4" /> 角色卡
        </TabsTrigger>
      </TabsList>

      <TabsContent value="market">
        <Card>
          <CardHeader>
            <CardTitle>市场调研报告</CardTitle>
          </CardHeader>
          <CardContent className="prose dark:prose-invert max-w-none">
            {data.market_report ? (
              <pre className="whitespace-pre-wrap font-sans text-sm">
                 {JSON.stringify(data.market_report, null, 2)}
              </pre>
            ) : (
              <p className="text-muted-foreground italic">报告尚未生成</p>
            )}
          </CardContent>
        </Card>
      </TabsContent>

      <TabsContent value="world">
        <Card>
          <CardHeader>
            <CardTitle>世界观设定</CardTitle>
          </CardHeader>
          <CardContent className="prose dark:prose-invert max-w-none">
             {data.world_setting ? (
              <pre className="whitespace-pre-wrap font-sans text-sm">
                 {JSON.stringify(data.world_setting, null, 2)}
              </pre>
            ) : (
              <p className="text-muted-foreground italic">世界观尚未生成</p>
            )}
          </CardContent>
        </Card>
      </TabsContent>

      <TabsContent value="characters">
        <Card>
          <CardHeader>
            <CardTitle>角色设定</CardTitle>
          </CardHeader>
          <CardContent className="prose dark:prose-invert max-w-none">
            {data.characters ? (
              <pre className="whitespace-pre-wrap font-sans text-sm">
                {JSON.stringify(data.characters, null, 2)}
              </pre>
            ) : (
              <p className="text-muted-foreground italic">角色卡尚未生成</p>
            )}
          </CardContent>
        </Card>
      </TabsContent>
    </Tabs>
  );
}
