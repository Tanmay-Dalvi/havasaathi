import { Component, type ErrorInfo, type ReactNode } from "react";

interface Props {
  children: ReactNode;
}

interface State {
  hasError: boolean;
}

export class AppErrorBoundary extends Component<Props, State> {
  state: State = { hasError: false };

  static getDerivedStateFromError(): State {
    return { hasError: true };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("HawaSaathi UI boundary caught error:", error.message, info.componentStack);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div
          role="alert"
          className="rounded-2xl border border-rose-300 bg-rose-50 p-6 text-sm text-rose-950"
        >
          <h2 className="text-base font-bold">Unable to load this view</h2>
          <p className="mt-1">
            A view failed to render cleanly. Check your connection or reload to retry.
          </p>
          <button
            type="button"
            onClick={() => {
              this.setState({ hasError: false });
              window.location.reload();
            }}
            className="mt-4 rounded-xl bg-[#14452f] px-4 py-2 text-xs font-semibold text-white hover:bg-[#1c5a3e]"
          >
            Reload Application
          </button>
        </div>
      );
    }

    return this.props.children;
  }
}
