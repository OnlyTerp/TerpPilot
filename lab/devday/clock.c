/* The clock of a box: every program in it believes that it is the day on which its requests were written. Loaded before anything else (LD_PRELOAD), and only the clock on the wall is another one.
   And nothing waits until it is on the disk: a box is thrown away afterwards, and on a machine with a busy disk that wait was minutes, which no version is to blame for. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdlib.h>
#include <sys/time.h>
#include <time.h>
static long shift(void) { static long s; static int read; if (!read) { const char *e = getenv("DEVDAY_SHIFT"); s = e ? atol(e) : 0; read = 1; } return s; }
int clock_gettime(clockid_t which, struct timespec *t) {
    static int (*real)(clockid_t, struct timespec *); if (!real) real = dlsym(RTLD_NEXT, "clock_gettime");
    int r = real(which, t); if (!r && (which == CLOCK_REALTIME || which == CLOCK_REALTIME_COARSE)) t->tv_sec += shift(); return r;
}
time_t time(time_t *out) { struct timespec t; clock_gettime(CLOCK_REALTIME, &t); if (out) *out = t.tv_sec; return t.tv_sec; }
int gettimeofday(struct timeval *restrict tv, void *restrict zone) { struct timespec t; clock_gettime(CLOCK_REALTIME, &t); if (tv) { tv->tv_sec = t.tv_sec; tv->tv_usec = t.tv_nsec / 1000; } return 0; }
int fsync(int fd) { (void)fd; return 0; }
int fdatasync(int fd) { (void)fd; return 0; }
