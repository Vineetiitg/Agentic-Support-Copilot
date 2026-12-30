import { forwardRef, type ButtonHTMLAttributes } from 'react'
import { cn } from '@/lib/utils'

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'default' | 'ghost' | 'outline' | 'destructive'
  size?: 'default' | 'sm' | 'lg' | 'icon'
}

const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant = 'default', size = 'default', ...props }, ref) => {
    return (
      <button
        ref={ref}
        className={cn(
          'inline-flex items-center justify-center rounded-lg font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-600/30 disabled:opacity-50 disabled:pointer-events-none cursor-pointer',
          {
            'bg-blue-600 hover:bg-blue-700 text-white': variant === 'default',
            'hover:bg-slate-100 text-slate-700 hover:text-slate-900': variant === 'ghost',
            'border border-slate-200 bg-white hover:bg-slate-50 hover:border-slate-300 text-slate-800': variant === 'outline',
            'bg-red-600 hover:bg-red-700 text-white': variant === 'destructive',
          },
          {
            'h-9 px-3.5 text-sm': size === 'default',
            'h-8 px-3 text-xs': size === 'sm',
            'h-10 px-5 text-sm': size === 'lg',
            'h-8 w-8 p-0': size === 'icon',
          },
          className
        )}
        {...props}
      />
    )
  }
)
Button.displayName = 'Button'
export { Button }
