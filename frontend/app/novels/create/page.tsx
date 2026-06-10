'use client';

import { useEffect, useMemo, useState } from 'react';
import { useRouter } from 'next/navigation';
import api from '@/lib/api';
import { Layout } from '@/components/Layout';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card';
import { ChevronDown, ChevronUp, Loader2, RefreshCw } from 'lucide-react';
import tagsConfig from '../../../config/tags_config.json';

const PRESET_GENRES = tagsConfig.genres;

interface AuthorTemplateIndexEntry {
  template_id: string;
  template_name: string;
  genre_affinity: string[];
  style_tags: string[];
  version: string;
}

interface AuthorTemplateDetail {
  template_id: string;
  template_name: string;
  profile?: {
    description?: string;
    tone?: string;
  };
  generation_control?: {
    temperature_strategy?: {
      outlining?: number;
      drafting?: number;
      style_revision?: number;
      final_polish?: number;
    };
  };
}

interface AuthorRecommendation {
  template_id: string;
  template_name: string;
  score: number;
  match_reasons: string[];
  style_tags: string[];
}

// 获取选中标签的附加描述信息
function getGenreDescriptions(genres: string[]) {
  const descriptions: string[] = [];
  genres.forEach(genre => {
    const mapInfo = (tagsConfig.genre_to_biquge_map as Record<string, any>)[genre];
    if (mapInfo && mapInfo.desc) {
      descriptions.push(`【${genre}】: ${mapInfo.desc}`);
    }
  });
  return descriptions.length > 0 ? `\n题材风格要求：\n${descriptions.join('\n')}` : '';
}

function buildPrompt(rawPrompt: string, title: string, genre: string, selectedGenresList: string[] = []) {
  const prompt = rawPrompt.trim();
  const descAddon = getGenreDescriptions(selectedGenresList);
  
  if (prompt) {
    return `请以小说《${title}》为核心，题材为「${genre}」。${descAddon}\n\n用户原始想法：${prompt}\n\n请先补全世界观与角色动机，再确保首章具备强钩子与可持续连载节奏。`;
  }
  return `请围绕小说《${title}》进行创作，题材为「${genre}」。${descAddon}\n\n请自动补全：核心冲突、主角成长线、前三章悬念设计、可持续商业化卖点。首章要求高代入、高冲突、高留存。`;
}

export default function CreateNovelPage() {
  const router = useRouter();
  const [loading, setLoading] = useState(false);
  const [switchingTitle, setSwitchingTitle] = useState(false);
  const [generatingTitle, setGeneratingTitle] = useState(false);
  const [enhancingBrief, setEnhancingBrief] = useState(false);
  const [selectedGenres, setSelectedGenres] = useState<string[]>([]);
  const [titleCandidates, setTitleCandidates] = useState<string[]>([]);
  const [optimizedTitle, setOptimizedTitle] = useState('');
  const [titleReasoning, setTitleReasoning] = useState('');
  const [enhancedPrompt, setEnhancedPrompt] = useState('');
  const [enhancedPoints, setEnhancedPoints] = useState<string[]>([]);
  const [authorTemplates, setAuthorTemplates] = useState<AuthorTemplateIndexEntry[]>([]);
  const [authorTemplateDetail, setAuthorTemplateDetail] = useState<AuthorTemplateDetail | null>(null);
  const [selectedAuthorId, setSelectedAuthorId] = useState('');
  const [authorSelectionSource, setAuthorSelectionSource] = useState<'manual' | 'auto' | ''>('');
  const [authorRecommendations, setAuthorRecommendations] = useState<AuthorRecommendation[]>([]);
  const [matchedStyleAnchor, setMatchedStyleAnchor] = useState<string | null>(null);
  const [ragContextRefs, setRagContextRefs] = useState<any[]>([]);
  const [showRagContext, setShowRagContext] = useState(false);
  const [loadingAuthors, setLoadingAuthors] = useState(false);
  const [recommendingAuthor, setRecommendingAuthor] = useState(false);
  const [formData, setFormData] = useState({
    title: '',
    genre: '',
    total_chapters: 10,
    prompt: '',
  });

  const [showMoreGenres, setShowMoreGenres] = useState(false);
  const INITIAL_GENRE_COUNT = 18; // 默认展示两行左右的标签，大约18个

  const mergedGenre = useMemo(
    () => [...selectedGenres, formData.genre.trim()].filter(Boolean).join(' / ') || '通用',
    [selectedGenres, formData.genre]
  );
  const effectiveTitle = optimizedTitle || '未定书名';
  const fallbackPrompt = buildPrompt(formData.prompt, effectiveTitle, mergedGenre, selectedGenres);

  useEffect(() => {
    const loadAuthorTemplates = async () => {
      try {
        setLoadingAuthors(true);
        const res = await api.get('/author-templates');
        const templates = Array.isArray(res.data?.templates) ? res.data.templates : [];
        setAuthorTemplates(templates);
      } catch {
        setAuthorTemplates([]);
      } finally {
        setLoadingAuthors(false);
      }
    };
    loadAuthorTemplates();
  }, []);

  useEffect(() => {
    if (!selectedAuthorId) {
      setAuthorTemplateDetail(null);
      return;
    }
    let canceled = false;
    const loadTemplateDetail = async () => {
      try {
        const res = await api.get(`/author-templates/${selectedAuthorId}`);
        if (!canceled) {
          setAuthorTemplateDetail(res.data);
        }
      } catch {
        if (!canceled) {
          setAuthorTemplateDetail(null);
        }
      }
    };
    loadTemplateDetail();
    return () => {
      canceled = true;
    };
  }, [selectedAuthorId]);

  useEffect(() => {
    const hint = formData.title.trim();
    if (!hint) {
      setTitleCandidates([]);
      setOptimizedTitle('');
      setTitleReasoning('');
      return;
    }
    let canceled = false;
    const timer = setTimeout(async () => {
      try {
        setGeneratingTitle(true);
        const res = await api.post('/novels/preview-title-suggestions', {
          title_hint: hint,
          genre: mergedGenre
        });
        if (canceled) {
          return;
        }
        const candidates = Array.isArray(res.data?.candidates) ? res.data.candidates : [];
        const cleaned = candidates.filter((t: unknown) => typeof t === 'string' && t.trim()).map((t: string) => t.trim());
        if (cleaned.length > 0) {
          setTitleCandidates(cleaned);
          setOptimizedTitle(cleaned[0]);
        } else {
          setTitleCandidates([hint.slice(0, 12)]);
          setOptimizedTitle(hint.slice(0, 12));
        }
        setTitleReasoning(typeof res.data?.reasoning === 'string' ? res.data.reasoning : '');
      } catch {
        if (canceled) {
          return;
        }
        setTitleCandidates([hint.slice(0, 12)]);
        setOptimizedTitle(hint.slice(0, 12));
        setTitleReasoning('');
      } finally {
        if (!canceled) {
          setGeneratingTitle(false);
        }
      }
    }, 450);
    return () => {
      canceled = true;
      clearTimeout(timer);
    };
  }, [formData.title, mergedGenre]);

  useEffect(() => {
    const titleForBrief = (optimizedTitle || formData.title || '').trim();
    if (!titleForBrief) {
      setEnhancedPrompt('');
      setEnhancedPoints([]);
      return;
    }
    let canceled = false;
    const timer = setTimeout(async () => {
      try {
        setEnhancingBrief(true);
        const res = await api.post('/novels/preview-enhanced-brief', {
          title: titleForBrief,
          genre: mergedGenre,
          user_prompt: formData.prompt,
        });
        if (!canceled) {
          setEnhancedPrompt(res.data?.enhanced_prompt || fallbackPrompt);
          setEnhancedPoints(Array.isArray(res.data?.summary_points) ? res.data.summary_points : []);
        }
      } catch {
        if (!canceled) {
          setEnhancedPrompt(fallbackPrompt);
          setEnhancedPoints([]);
        }
      } finally {
        if (!canceled) {
          setEnhancingBrief(false);
        }
      }
    }, 500);
    return () => {
      canceled = true;
      clearTimeout(timer);
    };
  }, [optimizedTitle, formData.title, formData.prompt, mergedGenre, fallbackPrompt]);

  const toggleGenre = (genre: string) => {
    setSelectedGenres((prev) => (
      prev.includes(genre) ? prev.filter((g) => g !== genre) : [...prev, genre]
    ));
  };

  const switchTitle = () => {
    if (titleCandidates.length <= 1) {
      return;
    }
    setSwitchingTitle(true);
    setTitleCandidates((prev) => {
      const rotated = [...prev.slice(1), prev[0]];
      setOptimizedTitle(rotated[0]);
      return rotated;
    });
    setTimeout(() => setSwitchingTitle(false), 250);
  };

  const refreshEnhancedBrief = async () => {
    const titleForBrief = (optimizedTitle || formData.title || '').trim();
    if (!titleForBrief) {
      return;
    }
    try {
      setEnhancingBrief(true);
      const res = await api.post('/novels/preview-enhanced-brief', {
        title: titleForBrief,
        genre: mergedGenre,
        user_prompt: formData.prompt,
      });
      setEnhancedPrompt(res.data?.enhanced_prompt || fallbackPrompt);
      setEnhancedPoints(Array.isArray(res.data?.summary_points) ? res.data.summary_points : []);
    } catch {
      setEnhancedPrompt(fallbackPrompt);
      setEnhancedPoints([]);
    } finally {
      setEnhancingBrief(false);
    }
  };

  const handleAutoRecommendAuthor = async () => {
    try {
      setRecommendingAuthor(true);
      const res = await api.post('/author-templates/recommend', {
        title: optimizedTitle || formData.title || '',
        genre: mergedGenre,
        genre_tags: selectedGenres,
        user_prompt: formData.prompt,
        top_k: 3
      });
      const recommendations = Array.isArray(res.data?.recommendations) ? res.data.recommendations : [];
      setAuthorRecommendations(recommendations);
      setMatchedStyleAnchor(res.data?.matched_style_anchor || null);
      setRagContextRefs(res.data?.rag_refs || []);
      if (recommendations.length > 0) {
        setSelectedAuthorId(recommendations[0].template_id);
        setAuthorSelectionSource('auto');
      }
    } catch {
      setAuthorRecommendations([]);
    } finally {
      setRecommendingAuthor(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);

    try {
      const novelResponse = await api.post('/novels', {
        title: optimizedTitle || formData.title,
        source_title: formData.title.trim(),
        genre: mergedGenre,
        genre_tags: selectedGenres,
        initial_prompt: enhancedPrompt || fallbackPrompt,
        author_profile_id: selectedAuthorId || null,
        author_selection_source: selectedAuthorId ? (authorSelectionSource || 'manual') : null,
        total_chapters: Number(formData.total_chapters),
      });
      
      const novelId = novelResponse.data.id;
      router.push(`/novels/${novelId}`);
    } catch {
      console.error('创建小说失败');
      alert('创建小说失败，请查看控制台日志。');
    } finally {
      setLoading(false);
    }
  };

  return (
    <Layout>
      <div className="max-w-2xl mx-auto">
        <Card>
          <CardHeader>
            <CardTitle>创建新小说</CardTitle>
            <CardDescription>开启 AI 辅助创作之旅。</CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit} className="space-y-6">
              <div className="space-y-2">
                <label className="text-sm font-medium">书名提示词</label>
                <Input
                  required
                  value={formData.title}
                  onChange={(e) => setFormData({ ...formData, title: e.target.value })}
                  placeholder="例如：普通少女嫁入豪门后卷入内斗"
                />
                <p className="text-xs text-muted-foreground">这里输入的是命名提示词，不是最终书名。</p>
              </div>

              <div className="space-y-2">
                <label className="text-sm font-medium">题材</label>
                <div className="flex flex-wrap gap-2">
                  {(showMoreGenres ? PRESET_GENRES : PRESET_GENRES.slice(0, INITIAL_GENRE_COUNT)).map((genre) => (
                    <Button
                      key={genre}
                      type="button"
                      variant={selectedGenres.includes(genre) ? 'default' : 'outline'}
                      className="h-8 px-3"
                      onClick={() => toggleGenre(genre)}
                    >
                      {genre}
                    </Button>
                  ))}
                  {PRESET_GENRES.length > INITIAL_GENRE_COUNT && (
                    <Button
                      type="button"
                      variant="ghost"
                      className="h-8 px-3 text-muted-foreground hover:text-primary"
                      onClick={() => setShowMoreGenres(!showMoreGenres)}
                    >
                      {showMoreGenres ? '收起' : `更多 (${PRESET_GENRES.length - INITIAL_GENRE_COUNT}) ...`}
                    </Button>
                  )}
                </div>
                <Input
                  value={formData.genre}
                  onChange={(e) => setFormData({ ...formData, genre: e.target.value })}
                  placeholder="可自定义补充题材，如：职场复仇、豪门博弈"
                />
                <p className="text-xs text-muted-foreground">可多选固定标签，也可输入自定义题材。</p>
              </div>

              <div className="space-y-2">
                <label className="text-sm font-medium">预计章节数</label>
                <Input
                  type="number"
                  min={1}
                  required
                  value={formData.total_chapters}
                  onChange={(e) => setFormData({ ...formData, total_chapters: Number(e.target.value) })}
                />
              </div>

              <div className="space-y-2">
                <label className="text-sm font-medium">初始提示词 (可选)</label>
                <textarea
                  className="flex min-h-[100px] w-full rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50"
                  value={formData.prompt}
                  onChange={(e) => setFormData({ ...formData, prompt: e.target.value })}
                  placeholder="描述你的故事构思、世界观设定、主要角色..."
                />
                <p className="text-xs text-muted-foreground">
                  若为空，系统会根据书名与题材自动补全创作要求（不输出具体剧情）。
                </p>
              </div>

              <Card className="bg-muted/20">
                <CardHeader className="space-y-1">
                  <CardTitle className="text-base">作者模板（可手选 / 自动推荐）</CardTitle>
                  <CardDescription>将写作温度策略与风格偏好绑定到本书。</CardDescription>
                </CardHeader>
                <CardContent className="space-y-3">
                  <div className="flex items-center gap-2">
                    <select
                      className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                      value={selectedAuthorId}
                      onChange={(e) => {
                        setSelectedAuthorId(e.target.value);
                        setAuthorSelectionSource(e.target.value ? 'manual' : '');
                      }}
                      disabled={loadingAuthors}
                    >
                      <option value="">不指定作者模板（使用默认策略）</option>
                      {authorTemplates.map((template) => (
                        <option key={template.template_id} value={template.template_id}>
                          {template.template_name}
                        </option>
                      ))}
                    </select>
                    <Button
                      type="button"
                      variant="outline"
                      onClick={handleAutoRecommendAuthor}
                      disabled={recommendingAuthor}
                    >
                      {recommendingAuthor ? <Loader2 className="h-4 w-4 animate-spin" /> : '自动推荐'}
                    </Button>
                  </div>
                  {authorRecommendations.length > 0 && (
                    <div className="space-y-1 text-xs text-muted-foreground">
                      {authorRecommendations.map((item) => (
                        <p key={item.template_id}>
                          {item.template_name}（匹配分 {item.score}）· {item.match_reasons.join(' / ') || '规则推荐'}
                        </p>
                      ))}
                      {matchedStyleAnchor && (
                        <div className="mt-2 p-2 bg-primary/5 rounded-md border border-primary/10">
                          <p className="text-primary font-medium flex items-center justify-between cursor-pointer" onClick={() => setShowRagContext(!showRagContext)}>
                            <span>
                              <span className="mr-1">🎯</span> 
                              RAG 预测锚点小说：{matchedStyleAnchor}
                            </span>
                            {showRagContext ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
                          </p>
                          {showRagContext && ragContextRefs.length > 0 && (
                            <div className="mt-2 space-y-2 border-t border-primary/10 pt-2">
                              <p className="text-muted-foreground text-[10px] mb-1">
                                将在写作时作为风格参考片段传给大模型（节选）：
                              </p>
                              {ragContextRefs.map((ref, idx) => (
                                <div key={idx} className="text-xs bg-background/50 p-2 rounded italic text-muted-foreground line-clamp-3">
                                  "{ref.text}"
                                </div>
                              ))}
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  )}
                  {authorTemplateDetail && (
                    <div className="space-y-1 rounded-md border p-3 text-xs">
                      <p className="font-medium">{authorTemplateDetail.template_name}</p>
                      <p className="text-muted-foreground">{authorTemplateDetail.profile?.description || '暂无描述'}</p>
                      <p className="text-muted-foreground">
                        温度策略：大纲 {authorTemplateDetail.generation_control?.temperature_strategy?.outlining ?? '-'} / 正文 {authorTemplateDetail.generation_control?.temperature_strategy?.drafting ?? '-'} / 修订 {authorTemplateDetail.generation_control?.temperature_strategy?.style_revision ?? '-'} / 润色 {authorTemplateDetail.generation_control?.temperature_strategy?.final_polish ?? '-'}
                      </p>
                      {authorSelectionSource && (
                        <p className="text-muted-foreground">当前选择来源：{authorSelectionSource === 'auto' ? '自动推荐' : '手动选择'}</p>
                      )}
                    </div>
                  )}
                </CardContent>
              </Card>

              <Card className="bg-muted/20">
                <CardHeader>
                  <CardTitle className="text-base">提交前智能润色预览</CardTitle>
                </CardHeader>
                <CardContent className="space-y-3 text-sm">
                  <div className="space-y-1">
                    <div className="flex items-center justify-between">
                      <p className="text-muted-foreground">优化后书名</p>
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        className="h-7 px-2"
                        onClick={switchTitle}
                        disabled={!optimizedTitle || titleCandidates.length <= 1 || generatingTitle}
                      >
                        {(switchingTitle || generatingTitle) ? <Loader2 className="h-3 w-3 animate-spin" /> : <RefreshCw className="h-3 w-3" />}
                        <span className="ml-1">换一个</span>
                      </Button>
                    </div>
                    <p className="font-medium">{optimizedTitle || '请先输入书名'}</p>
                    {titleReasoning && <p className="text-xs text-muted-foreground">{titleReasoning}</p>}
                  </div>
                  <div className="space-y-1">
                    <p className="text-muted-foreground">最终题材</p>
                    <div className="flex flex-wrap gap-2">
                      {(selectedGenres.length > 0 || formData.genre.trim()) ? (
                        [...selectedGenres, formData.genre.trim()].filter(Boolean).map((g) => (
                          <Badge key={g} variant="secondary">{g}</Badge>
                        ))
                      ) : (
                        <Badge variant="outline">通用</Badge>
                      )}
                    </div>
                  </div>
                  <div className="space-y-1">
                    <div className="flex items-center justify-between">
                      <p className="text-muted-foreground">传递给 Agent 的创作要求（实时扩写）</p>
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        className="h-7 px-2"
                        onClick={refreshEnhancedBrief}
                        disabled={enhancingBrief || !(optimizedTitle || formData.title)}
                      >
                        {enhancingBrief ? <Loader2 className="h-3 w-3 animate-spin" /> : <RefreshCw className="h-3 w-3" />}
                        <span className="ml-1">增强重写</span>
                      </Button>
                    </div>
                    <p className="leading-6">{enhancedPrompt || fallbackPrompt}</p>
                    {enhancedPoints.length > 0 && (
                      <div className="pt-1 space-y-1">
                        <p className="text-muted-foreground">要求要点（不含剧情）</p>
                        {enhancedPoints.map((point, index) => (
                          <p key={`${point}-${index}`} className="text-xs text-muted-foreground">- {point}</p>
                        ))}
                      </div>
                    )}
                  </div>
                </CardContent>
              </Card>

              <div className="flex justify-end gap-4">
                <Button type="button" variant="ghost" onClick={() => router.back()}>
                  取消
                </Button>
                <Button type="submit" disabled={loading}>
                  {loading && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
                  创建小说
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      </div>
    </Layout>
  );
}
