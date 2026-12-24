import type { Metadata } from 'next';
import { TryGuide } from '@/components/try/TryGuide';

export const metadata: Metadata = {
  title: '试聊 Brain — 投资第二大脑',
  description: '用真实问题试聊 InvestBrain，看它如何把投资纪律、行为审计与锚点串成可复核的判断过程。',
  alternates: { canonical: '/try/' },
};

export default function TryPage() {
  return (
    <div className="flex-1 overflow-y-auto">
      <TryGuide />
    </div>
  );
}