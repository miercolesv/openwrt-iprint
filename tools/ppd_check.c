/*
 * Ask an IPP printer for its attributes and build a driverless PPD from them,
 * as CUPS does for "lpadmin -m everywhere". Prints the PPD path or the reason
 * CUPS would refuse the printer.
 *
 * It needs CUPS's private headers and a static libcups from a source tree:
 *   tar xzf build/cups-2.4.16.tgz && cd cups-2.4.16 && ./configure --disable-shared \
 *     --with-tls=no --with-dnssd=no && make -C cups libcups.a && cd ..
 *   gcc -I cups-2.4.16 -I cups-2.4.16/cups tools/ppd_check.c cups-2.4.16/cups/libcups.a \
 *     -lpthread -lm -lz -o ppd_check
 * Usage: ppd_check ipp://HOST:8631/ipp/print
 */
#include "cups/cups-private.h"
#include "cups/ppd-private.h"
int main(int argc, char **argv) {
  http_t *http; ipp_t *req, *resp; char uri[1024], host[256], scheme[32], user[32], res[256], buf[1024]; int port;
  static const char * const pattrs[] = { "all", "media-col-database" };
  if (argc != 2) return 2;
  httpSeparateURI(HTTP_URI_CODING_ALL, argv[1], scheme, sizeof(scheme), user, sizeof(user), host, sizeof(host), &port, res, sizeof(res));
  http = httpConnect2(host, port, NULL, AF_UNSPEC, HTTP_ENCRYPTION_IF_REQUESTED, 1, 30000, NULL);
  req = ippNewRequest(IPP_OP_GET_PRINTER_ATTRIBUTES);
  ippAddString(req, IPP_TAG_OPERATION, IPP_TAG_URI, "printer-uri", NULL, argv[1]);
  ippAddStrings(req, IPP_TAG_OPERATION, IPP_TAG_KEYWORD, "requested-attributes", 2, NULL, pattrs);
  resp = cupsDoRequest(http, req, res);
  if (!_ppdCreateFromIPP(buf, sizeof(buf), resp)) { printf("FAIL: %s\n", cupsLastErrorString()); return 1; }
  printf("OK: %s\n", buf); return 0;
}
