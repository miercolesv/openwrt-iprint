// SPDX-License-Identifier: GPL-2.0-or-later
#include <cups/raster.h>
#include "job.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <stdexcept>
#include <unistd.h>
#include <vector>

namespace {
// The printer places the first raster row and column 0.16811 in from the
// sheet edges, the printable-area margin Brother uses for its monochrome
// laser raster on every side: 101 dots at 600 dpi. Input raster covers the
// entire sheet, so crop it to that area. hl1210w.conf advertises the same
// margins (4.27 mm).
constexpr unsigned side = 101, top = 101, bottom = 101;
constexpr unsigned char bayer[4][4] = {
    {0, 8, 2, 10}, {12, 4, 14, 6}, {3, 11, 1, 9}, {15, 7, 13, 5}
};

// brlaser's pull callback has no context argument. Each filter process
// handles exactly one document and writes only to the backend socket.
cups_raster_t *raster;
cups_page_header2_t h;
std::vector<unsigned char> row;
unsigned y;

void read_row() {
    if (cupsRasterReadPixels(raster, row.data(), h.cupsBytesPerLine) != h.cupsBytesPerLine)
        throw std::runtime_error("Incomplete raster page");
    ++y;
}

bool next_line(std::vector<uint8_t>& bits) {
    read_row();
    std::fill(bits.begin(), bits.end(), 0);
    for (unsigned x = side; x < h.cupsWidth - side; ++x) {
        bool ink;
        if (h.cupsBitsPerPixel == 1) {
            ink = row[x / 8] & (0x80 >> (x % 8)); // PWG black_1
        } else {
            ink = row[x] < (bayer[(y-1) % 4][x % 4] * 16 + 8); // sGray
        }
        if (ink) bits[(x-side) / 8] |= 0x80 >> ((x-side) % 8);
    }
    return true;
}

const char *paper() {
    if (h.HWResolution[0] != 600 || h.HWResolution[1] != 600 ||
        h.Duplex || h.cupsColorOrder != CUPS_ORDER_CHUNKED || h.cupsNumColors != 1)
        throw std::runtime_error("Expected 600 dpi, simplex monochrome raster");
    const bool gray = h.cupsColorSpace == CUPS_CSPACE_SW && h.cupsBitsPerPixel == 8;
    const bool black = h.cupsColorSpace == CUPS_CSPACE_K && h.cupsBitsPerPixel == 1;
    if ((!gray && !black) || h.cupsBitsPerColor != h.cupsBitsPerPixel)
        throw std::runtime_error("Unsupported raster color space");

    struct Sheet { unsigned w, h; const char *name; };
    for (const Sheet& s : std::array<Sheet, 2>{{{4961, 7016, "A4"}, {5100, 6600, "LETTER"}}}) {
        if (h.cupsWidth >= s.w-2 && h.cupsWidth <= s.w+2 &&
            h.cupsHeight >= s.h-2 && h.cupsHeight <= s.h+2 &&
            h.cupsBytesPerLine == (h.cupsWidth * h.cupsBitsPerPixel + 7) / 8)
            return s.name;
    }
    throw std::runtime_error("Expected full-page A4 or Letter raster");
}

void convert() {
    const char *title = std::getenv("IPP_JOB_NAME");
    job output(stdout, title ? std::string(title).substr(0, 79) : "OpenWrt");
    while (cupsRasterReadHeader2(raster, &h)) {
        page_params p{};
        p.papersize = paper();
        p.num_copies = 1;
        p.resolution = 600;
        p.sourcetray = "AUTO";
        p.mediatype = "PLAIN";
        row.resize(h.cupsBytesPerLine);
        y = 0;
        while (y < top) read_row();
        output.encode_page(p, h.cupsHeight-top-bottom, (h.cupsWidth-2*side+7)/8, next_line);
        while (y < h.cupsHeight) read_row();
        if (std::ferror(stdout)) throw std::runtime_error("Printer disconnected");
        std::fprintf(stderr, "ATTR: job-impressions-completed=%d\n", output.pages());
    }
    if (!output.pages()) throw std::runtime_error("No raster pages");
}
}

int main(int argc, char **argv) {
    if (argc != 2) return 1;
    const int fd = open(argv[1], O_RDONLY);
    if (fd < 0) { std::perror("open document"); return 1; }
    raster = cupsRasterOpen(fd, CUPS_RASTER_READ);
    if (!raster) { close(fd); return 1; }
    int status = 0;
    try {
        convert();
        if (std::fflush(stdout) != 0 || std::ferror(stdout))
            throw std::runtime_error("Printer write failed");
    } catch (const std::exception& e) {
        std::fprintf(stderr, "ERROR: %s\n", e.what());
        status = 1;
    }
    cupsRasterClose(raster);
    close(fd);
    return status;
}
