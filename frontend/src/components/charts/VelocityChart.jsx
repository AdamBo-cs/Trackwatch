import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';

export default function VelocityChart({ data }) {
  if (!data || data.length === 0) return null;

  return (
    <div className="h-64 w-full mt-4">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 5, right: 20, left: -20, bottom: 5 }}>
          <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#e5e7eb" />
          <XAxis 
            dataKey="time" 
            tick={{ fontSize: 12, fill: '#6b7280' }} 
            tickFormatter={(val) => `${val}s`} 
            axisLine={false} 
            tickLine={false} 
          />
          <YAxis 
            yAxisId="left" 
            tick={{ fontSize: 12, fill: '#6b7280' }} 
            axisLine={false} 
            tickLine={false} 
          />
          <Tooltip 
            contentStyle={{ borderRadius: '12px', border: 'none', boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)' }}
            labelFormatter={(label) => `Temps: ${label}s`}
          />
          <Line 
            yAxisId="left"
            type="monotone" 
            dataKey="velocity" 
            stroke="#6366f1" 
            strokeWidth={3}
            dot={false}
            activeDot={{ r: 6, fill: '#6366f1', stroke: '#fff', strokeWidth: 2 }}
            name="Vitesse (m/s)"
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
