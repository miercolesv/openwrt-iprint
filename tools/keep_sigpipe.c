/* LD_PRELOAD shim: refuse to change SIGPIPE's action, to show what happens without libcups' SIG_IGN. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <signal.h>
int sigaction(int sig, const struct sigaction *act, struct sigaction *old) {
    static int (*real)(int, const struct sigaction *, struct sigaction *);
    if (!real) real = dlsym(RTLD_NEXT, "sigaction");
    if (sig == SIGPIPE) return 0;
    return real(sig, act, old);
}
sighandler_t signal(int sig, sighandler_t h) { if (sig == SIGPIPE) return SIG_DFL; return ((sighandler_t (*)(int, sighandler_t))dlsym(RTLD_NEXT, "signal"))(sig, h); }
sighandler_t sigset(int sig, sighandler_t h) { if (sig == SIGPIPE) return SIG_DFL; return ((sighandler_t (*)(int, sighandler_t))dlsym(RTLD_NEXT, "sigset"))(sig, h); }
