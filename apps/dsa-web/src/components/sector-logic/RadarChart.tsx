/**
 * RadarChart: renders a radar/spider chart using recharts.
 */

import {
  RadarChart,
  PolarGrid,
  PolarAngleAxis,
  PolarRadiusAxis,
  Radar,
  ResponsiveContainer,
} from 'recharts';

interface RadarDimension {
  name: string;
  score: number;
  max?: number;
}

interface RadarChartProps {
  dimensions: RadarDimension[];
  height?: number;
  color?: string;
  showGrid?: boolean;
}

export function RadarChartComponent({
  dimensions,
  height = 300,
  color = '#3B82F6',
  showGrid = true,
}: RadarChartProps) {
  const maxScore = Math.max(...dimensions.map((d) => d.max ?? 10), 10);

  return (
    <ResponsiveContainer width="100%" height={height}>
      <RadarChart data={dimensions}>
        {showGrid && <PolarGrid stroke="hsl(var(--muted))" />}
        <PolarAngleAxis
          dataKey="name"
          tick={{ fill: 'hsl(var(--foreground))', fontSize: 12 }}
        />
        <PolarRadiusAxis
          angle={90}
          domain={[0, maxScore]}
          tick={{ fill: 'hsl(var(--muted-foreground))', fontSize: 10 }}
          axisLine={false}
        />
        <Radar
          name="Score"
          dataKey="score"
          stroke={color}
          fill={color}
          fillOpacity={0.3}
          strokeWidth={2}
        />
      </RadarChart>
    </ResponsiveContainer>
  );
}
