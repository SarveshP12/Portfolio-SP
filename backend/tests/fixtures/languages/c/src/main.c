#include <stdio.h>
#include <stdlib.h>
#include "buffer.h"

/* Entry point: fills a buffer and prints it. */
int main(void) {
    const char *name = getenv("APP_NAME");
    struct buffer *buf = buffer_new(64);
    buffer_append(buf, name ? name : "demo");
    printf("%s\n", buf->data);
    buffer_free(buf);
    return 0;
}
