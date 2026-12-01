import { ReactNode } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { cn } from "@/lib/utils"
import { ArrowUp, ArrowDown, TrendingUp, TrendingDown, Minus } from "lucide-react"

interface MetricCardProps {
  title: string
  value: string | number
  description?: string
  icon?: ReactNode
  variant?: "default" | "success" | "warning" | "destructive" | "prediction" | "blue"
  trend?: {
    value: number
    label: string
  }
  className?: string
}

export function MetricCard({
  title,
  value,
  description,
  icon,
  variant = "default",
  trend,
  className
}: MetricCardProps) {
  const variantStyles = {
    default: "border-border bg-gradient-to-br from-card to-muted/40 dark:from-card dark:to-background",
    blue: "border-blue-500/20 bg-gradient-to-br from-blue-500/10 via-card to-card dark:from-blue-500/15 dark:via-card dark:to-card",
    success: "border-emerald-500/20 bg-gradient-to-br from-emerald-500/10 via-card to-card dark:from-emerald-500/15 dark:via-card dark:to-card",
    warning: "border-amber-500/20 bg-gradient-to-br from-amber-500/10 via-card to-card dark:from-amber-500/15 dark:via-card dark:to-card", 
    destructive: "border-red-500/20 bg-gradient-to-br from-red-500/10 via-card to-card dark:from-red-500/15 dark:via-card dark:to-card",
    prediction: "border-indigo-500/20 bg-gradient-to-br from-indigo-500/10 via-card to-card dark:from-indigo-500/15 dark:via-card dark:to-card"
  }

  const iconStyles = {
    default: "text-muted-foreground",
    blue: "text-blue-600 dark:text-blue-400",
    success: "text-emerald-600 dark:text-emerald-400",
    warning: "text-amber-600 dark:text-amber-400",
    destructive: "text-red-600 dark:text-red-400", 
    prediction: "text-indigo-600 dark:text-indigo-400"
  }

  const getTrendIcon = (value: number) => {
    if (value > 0) return <ArrowUp className="h-3 w-3" />
    if (value < 0) return <ArrowDown className="h-3 w-3" />
    return <Minus className="h-3 w-3" />
  }

  const getTrendColor = (value: number) => {
    if (value > 0) return "text-emerald-600 dark:text-emerald-400"
    if (value < 0) return "text-red-600 dark:text-red-400"
    return "text-muted-foreground"
  }

  return (
    <Card className={cn(
      variantStyles[variant], 
      "relative overflow-hidden transition-all duration-300 hover:shadow-lg hover:-translate-y-1 border",
      className
    )}>
      {/* Decorative corner accents */}
      <div className="absolute top-0 right-0 w-24 h-24 bg-gradient-to-br opacity-20 dark:opacity-25 rounded-full blur-xl scale-150 transform -translate-x-12 -translate-y-12" 
           style={{ background: variant === "blue" ? "linear-gradient(135deg, #3b82f6, #818cf8)" : 
                           variant === "success" ? "linear-gradient(135deg, #10b981, #34d399)" :
                           variant === "warning" ? "linear-gradient(135deg, #f59e0b, #fbbf24)" :
                           variant === "destructive" ? "linear-gradient(135deg, #ef4444, #f87171)" :
                           variant === "prediction" ? "linear-gradient(135deg, #6366f1, #8b5cf6)" :
                           "linear-gradient(135deg, #64748b, #94a3b8)" }} />
      
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2 relative z-10">
        <div className="space-y-1">
          <CardTitle className="text-sm font-medium text-muted-foreground">{title}</CardTitle>
          {description && (
            <CardDescription className="text-xs text-muted-foreground/80">{description}</CardDescription>
          )}
        </div>
        {icon && (
          <div className={cn("h-10 w-10 rounded-xl flex items-center justify-center bg-background/70 dark:bg-white/10 backdrop-blur-sm shadow-sm", iconStyles[variant])}>
            {icon}
          </div>
        )}
      </CardHeader>
      <CardContent className="relative z-10">
        <div className={cn(
          "text-3xl font-bold transition-all duration-300",
          variant === "blue" ? "text-blue-700 dark:text-blue-300" : 
          variant === "success" ? "text-emerald-700 dark:text-emerald-300" :
          variant === "warning" ? "text-amber-700 dark:text-amber-300" :
          variant === "destructive" ? "text-red-700 dark:text-red-300" :
          variant === "prediction" ? "text-indigo-700 dark:text-indigo-300" :
          "text-foreground"
        )}>
          {value}
        </div>

        {trend && (
          <div className="flex items-center space-x-2 text-xs mt-2">
            <div className={cn(
              "flex items-center space-x-1 px-2 py-1 rounded-full text-xs font-medium transition-colors duration-200",
              trend.value > 0 ? "bg-green-100 text-green-700" : 
              trend.value < 0 ? "bg-red-100 text-red-700" : 
              "bg-slate-100 text-slate-700"
            )}>
              {getTrendIcon(trend.value)}
              <span className={getTrendColor(trend.value)}>
                {trend.value > 0 ? "+" : ""}{trend.value}%
              </span>
            </div>
            <span className="text-slate-500">{trend.label}</span>
          </div>
        )}
      </CardContent>
    </Card>
  )
}