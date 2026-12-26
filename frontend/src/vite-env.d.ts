/// <reference types="vite/client" />

declare module 'lucide-react' {
  import { FC, SVGProps } from 'react';
  export interface IconProps extends SVGProps<SVGSVGElement> {
    size?: number | string;
    color?: string;
    strokeWidth?: number | string;
    className?: string;
  }
  export type Icon = FC<IconProps>;
  export const LayoutDashboard: Icon;
  export const LineChart: Icon;
  export const Settings2: Icon;
  export const Zap: Icon;
  export const Brain: Icon;
  export const FlaskConical: Icon;
  export const BarChart3: Icon;
  export const Code2: Icon;
  export const Activity: Icon;
  export const Battery: Icon;
  export const BatteryCharging: Icon;
  export const Gauge: Icon;
  export const Clock: Icon;
  export const Play: Icon;
  export const Pause: Icon;
  export const Square: Icon;
  export const Eye: Icon;
  export const RefreshCw: Icon;
  export const CheckCircle: Icon;
  export const XCircle: Icon;
  export const AlertTriangle: Icon;
  export const Trash2: Icon;
  export const Download: Icon;
  export const FileText: Icon;
  export const Upload: Icon;
  export const Check: Icon;
  export const X: Icon;
  export const Info: Icon;
  export const Cpu: Icon;
  export const Database: Icon;
  export const HardDrive: Icon;
  export const Shield: Icon;
  export const AlertCircle: Icon;
  export const ChevronRight: Icon;
  export const ChevronDown: Icon;
}
