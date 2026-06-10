'use client';

import { useEffect, useState, useRef } from 'react';
import dynamic from 'next/dynamic';
import api from '@/lib/api';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Loader2 } from 'lucide-react';

interface GraphNode {
  id: string;
  label: string;
  type: string;
  color?: string;
  val?: number;
  description?: string;
  current_state?: unknown;
  major_events?: unknown[];
  properties?: Record<string, unknown>;
}

interface GraphLink {
  source: string | GraphNode;
  target: string | GraphNode;
  label: string;
  weight?: number;
  timestamp?: string;
  chapter_id?: string;
  chapter_title?: string;
  properties?: Record<string, unknown>;
  source_label?: string;
  target_label?: string;
}

interface GraphData {
  nodes: GraphNode[];
  links: GraphLink[];
  meta?: {
    node_count: number;
    link_count: number;
    relation_type_count: Record<string, number>;
  };
}

interface ChapterItem {
  id: string;
  title: string;
}

const ForceGraph2D = dynamic(() => import('react-force-graph-2d'), { ssr: false });

export function KnowledgeGraphViewer({ novelId, refreshToken = 0 }: { novelId: string; refreshToken?: number }) {
  const [data, setData] = useState<GraphData>({ nodes: [], links: [] });
  const [chapters, setChapters] = useState<ChapterItem[]>([]);
  const [selectedChapterId, setSelectedChapterId] = useState('');
  const [filterMode, setFilterMode] = useState<'upto' | 'exact'>('upto');
  const [loading, setLoading] = useState(true);
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);
  const [selectedLink, setSelectedLink] = useState<GraphLink | null>(null);
  const graphAreaRef = useRef<HTMLDivElement>(null);
  const [dimensions, setDimensions] = useState({ width: 600, height: 420 });

  useEffect(() => {
    fetchGraph();
    const interval = setInterval(fetchGraph, 10000); // Auto-refresh every 10s
    return () => clearInterval(interval);
  }, [novelId, refreshToken, selectedChapterId, filterMode]);

  useEffect(() => {
    const resize = () => {
      if (!graphAreaRef.current) {
        return;
      }
      setDimensions({
        width: graphAreaRef.current.clientWidth,
        height: 420
      });
    };
    resize();
    window.addEventListener('resize', resize);
    return () => window.removeEventListener('resize', resize);
  }, []);

  const fetchGraph = async () => {
    try {
      const params: Record<string, string> = { mode: filterMode };
      if (selectedChapterId) {
        params.chapter_id = selectedChapterId;
      }
      const res = await api.get(`/novels/${novelId}/graph`, { params });
      if (res.data && Array.isArray(res.data.nodes)) {
        setData(res.data);
      }
    } catch (error) {
      console.error('Failed to fetch graph:', error);
    } finally {
      setLoading(false);
    }
  };

  const fetchChapters = async () => {
    try {
      const res = await api.get(`/novels/${novelId}/chapters`);
      if (res.data?.chapters) {
        setChapters(res.data.chapters);
      }
    } catch (error) {
      console.error('Failed to fetch chapter list:', error);
    }
  };

  useEffect(() => {
    fetchChapters();
  }, [novelId, refreshToken]);

  if (loading) {
    return (
      <Card>
        <CardContent className="flex justify-center py-20">
          <Loader2 className="h-8 w-8 animate-spin" />
        </CardContent>
      </Card>
    );
  }

  return (
    <Card className="h-full">
      <CardHeader>
        <CardTitle>知识图谱 (实时) · 节点 {data.meta?.node_count ?? data.nodes.length} · 连线 {data.meta?.link_count ?? data.links.length}</CardTitle>
      </CardHeader>
      <CardContent className="p-0 overflow-hidden relative">
        <div className="px-4 py-3 border-b flex flex-wrap gap-3 items-center">
          <div className="flex items-center gap-2">
            <span className="text-sm text-muted-foreground">章节过滤</span>
            <select
              className="h-9 rounded-md border bg-background px-2 text-sm"
              value={selectedChapterId}
              onChange={(e) => setSelectedChapterId(e.target.value)}
            >
              <option value="">全部章节</option>
              {chapters.map((c) => (
                <option key={c.id} value={c.id}>{c.title}</option>
              ))}
            </select>
          </div>
          <div className="flex items-center gap-2">
            <span className="text-sm text-muted-foreground">模式</span>
            <button
              className={`h-9 px-3 rounded-md border text-sm ${filterMode === 'upto' ? 'bg-black text-white' : ''}`}
              onClick={() => setFilterMode('upto')}
            >
              演化到该章
            </button>
            <button
              className={`h-9 px-3 rounded-md border text-sm ${filterMode === 'exact' ? 'bg-black text-white' : ''}`}
              onClick={() => setFilterMode('exact')}
            >
              仅该章
            </button>
          </div>
        </div>
        {data.meta?.relation_type_count && Object.keys(data.meta.relation_type_count).length > 0 && (
          <div className="px-4 py-2 border-b flex flex-wrap gap-2">
            {Object.entries(data.meta.relation_type_count).map(([type, count]) => (
              <span key={type} className="text-xs px-2 py-1 rounded-full border bg-muted/30">
                {type}: {count}
              </span>
            ))}
          </div>
        )}
        {data.nodes.length === 0 ? (
          <div className="flex justify-center items-center h-[420px] text-muted-foreground">
            暂无图谱数据
          </div>
        ) : (
          <div>
            <div ref={graphAreaRef} className="h-[420px] border-b">
              <ForceGraph2D
                width={dimensions.width}
                height={dimensions.height}
                graphData={data}
                nodeLabel={(node) => {
                  const n = node as GraphNode;
                  return `${n.label} (${n.type})`;
                }}
                nodeColor={node => (node as GraphNode).color || '#9ca3af'}
                nodeRelSize={6}
                linkColor={() => '#e5e7eb'}
                linkWidth={(link) => {
                  const l = link as GraphLink;
                  const weight = l.weight ?? 0.6;
                  return Math.max(1.2, Math.min(6, weight * 6));
                }}
                linkLabel={(link) => (link as GraphLink).label}
                backgroundColor="#ffffff"
                linkDirectionalArrowLength={3.5}
                linkDirectionalArrowRelPos={1}
                linkCurvature={0.25}
                onNodeClick={(node) => {
                  setSelectedNode(node as GraphNode);
                  setSelectedLink(null);
                }}
                onLinkClick={(link) => {
                  setSelectedLink(link as GraphLink);
                  setSelectedNode(null);
                }}
              />
            </div>
            <div className="p-4 space-y-3">
              {selectedNode && (
                <div className="space-y-2">
                  <h4 className="font-semibold text-base">节点详情：{selectedNode.label}</h4>
                  <p className="text-sm text-muted-foreground">类型：{selectedNode.type}</p>
                  <p className="text-sm">{selectedNode.description || '暂无简介'}</p>
                  <div>
                    <p className="text-sm font-medium mb-1">当前状态</p>
                    <pre className="whitespace-pre-wrap text-xs bg-muted/40 p-2 rounded">
                      {selectedNode.current_state ? JSON.stringify(selectedNode.current_state, null, 2) : '暂无当前状态'}
                    </pre>
                  </div>
                  <div>
                    <p className="text-sm font-medium mb-1">重大事件</p>
                    <pre className="whitespace-pre-wrap text-xs bg-muted/40 p-2 rounded">
                      {selectedNode.major_events && selectedNode.major_events.length > 0
                        ? JSON.stringify(selectedNode.major_events, null, 2)
                        : '暂无重大事件'}
                    </pre>
                  </div>
                </div>
              )}
              {selectedLink && (
                <div className="space-y-2">
                  <h4 className="font-semibold text-base">连线详情：{selectedLink.label}</h4>
                  <p className="text-sm text-muted-foreground">
                    {selectedLink.source_label || (typeof selectedLink.source === 'string' ? selectedLink.source : selectedLink.source.label)}
                    {' → '}
                    {selectedLink.target_label || (typeof selectedLink.target === 'string' ? selectedLink.target : selectedLink.target.label)}
                  </p>
                  <p className="text-sm">权重：{selectedLink.weight ?? 0.6}</p>
                  <p className="text-sm text-muted-foreground">
                    章节：{selectedLink.chapter_title || selectedLink.chapter_id || '未知'} · 时间：{selectedLink.timestamp || '未知'}
                  </p>
                  <pre className="whitespace-pre-wrap text-xs bg-muted/40 p-2 rounded">
                    {selectedLink.properties ? JSON.stringify(selectedLink.properties, null, 2) : '暂无关系属性'}
                  </pre>
                </div>
              )}
              {!selectedNode && !selectedLink && (
                <div className="text-sm text-muted-foreground">
                  点击任意节点查看简介、当前状态与重大事件；点击连线查看关系详情。
                  {(data.meta?.link_count ?? data.links.length) < (data.meta?.node_count ?? data.nodes.length) / 2
                    ? ' 当前连线偏少，通常是因为章节尚未运行到图谱更新阶段，或关系抽取结果不足。'
                    : ''}
                </div>
              )}
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
