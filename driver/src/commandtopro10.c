/* SPDX-License-Identifier: GPL-2.0-or-later */
/*
 * commandtopro10: CUPS command filter for the Canon PIXMA PRO-10 (maintenance).
 *
 * Reads a CUPS command file (application/vnd.cups-command) and writes a printer job
 * that runs the maintenance commands it names:
 *
 *   Clean all, or Clean      print head cleaning, every ink    BJL @Cleaning=1ALL
 *   Clean deep               deep cleaning, every ink          BJL @Cleaning=2ALL
 *   PrintSelfTestPage        nozzle check pattern              BJL @TestPrint=NozzleCheck
 *   ReportLevels             nothing: CUPS's ipp backend already reports ink levels
 *
 * EXTRAPOLATED, not captured from Canon's PRO-10 driver. The command strings are those
 * of Canon's own GPL Linux driver source (cnijfilter, maintenance/src/util_cmd.h) and
 * Gutenprint's commandtocanon; the framing follows a nozzle check that Canon's Windows
 * driver sent a PIXMA PRO-1 (the PRO-10's sibling, same job format), as posted on
 * Canon's community forum: the job's IVEC StartJob and ModeShift, a BJL block naming a
 * maintenance job, the usual ControlMode=Common block with the time, a BJL block with
 * the command, then EndJob. The IVEC wrapper and BJL framing are the ones Canon's
 * driver sends the PRO-10 for printing (rastertopro10).
 *
 * Usage (as CUPS runs it): commandtopro10 job user title copies options [file]
 * Environment: PRO10_SETTIME=YYYYMMDDhhmmss fixes the BJL time stamp (tests).
 *
 * Security: anyone who may print to the queue can send a command file. Only the
 * commands above reach the printer, each at most once a job (sixteen deep cleanings
 * from one file would waste a lot of ink), and text from the file goes to stderr only as
 * printable ASCII, since cupsd acts on lines that start with PPD:, ATTR:, STATE:...
 */

#include <ctype.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <time.h>

static const char XML_START[] =
  "<?xml version=\"1.0\" encoding=\"utf-8\" ?><cmd xmlns:ivec=\"http://www.canon.com/ns/cmd/2008/07/common/\">"
  "<ivec:contents><ivec:operation>StartJob</ivec:operation><ivec:param_set servicetype=\"print\">"
  "<ivec:jobID>00000001</ivec:jobID><ivec:bidi>0</ivec:bidi></ivec:param_set></ivec:contents></cmd>"
  "<?xml version=\"1.0\" encoding=\"utf-8\" ?><cmd xmlns:ivec=\"http://www.canon.com/ns/cmd/2008/07/common/\" "
  "xmlns:vcn=\"http://www.canon.com/ns/cmd/2008/07/canon/\"><ivec:contents><ivec:operation>VendorCmd"
  "</ivec:operation><ivec:param_set servicetype=\"print\"><vcn:ijoperation>ModeShift</vcn:ijoperation>"
  "<vcn:ijmode>1</vcn:ijmode><ivec:jobID>00000001</ivec:jobID></ivec:param_set></ivec:contents></cmd>";

static const char XML_END[] =
  "<?xml version=\"1.0\" encoding=\"utf-8\" ?><cmd xmlns:ivec=\"http://www.canon.com/ns/cmd/2008/07/common/\">"
  "<ivec:contents><ivec:operation>EndJob</ivec:operation><ivec:param_set servicetype=\"print\">"
  "<ivec:jobID>00000001</ivec:jobID></ivec:param_set></ivec:contents></cmd>";

/* Text from the job, fit for a stderr message: printable ASCII only, at most 63 bytes. */
static const char *printable(const char *s, char buf[64])
{
  size_t j = 0;
  for (; *s && j < 63; s++)
    buf[j++] = *s >= 0x20 && *s < 0x7f ? *s : '?';
  buf[j] = 0;
  return buf;
}

static void bjl(const char *body)                 /* one ESC [K block of BJL lines */
{
  fwrite("\x1b[K\x02\x00\x00\x1f", 1, 7, stdout);
  printf("BJLSTART\n%sBJLEND\n", body);
}

int main(int argc, char *argv[])
{
  FILE *fp = stdin;
  if (argc < 6 || argc > 7) {
    fputs("Usage: commandtopro10 job user title copies options [file]\n", stderr);
    return 1;
  }
  if (argc == 7 && !(fp = fopen(argv[6], "r"))) {
    perror("ERROR: commandtopro10: open");
    return 1;
  }

  const char *cmds[16];
  int n = 0, status = 0;
  char line[1024], shown[64];
  while (fgets(line, sizeof line, fp)) {
    char *p = line, *e;
    while (isspace((unsigned char)*p))
      p++;
    for (e = p + strlen(p); e > p && isspace((unsigned char)e[-1]); e--)
      ;
    *e = 0;
    if (!*p || *p == '#')
      continue;
    const char *c = NULL;
    if (!strncasecmp(p, "Clean", 5) && (!p[5] || isspace((unsigned char)p[5]))) {
      char *what = p + 5;
      while (isspace((unsigned char)*what))
        what++;
      if (!*what || !strcasecmp(what, "all"))
        c = "@Cleaning=1ALL\n";
      else if (!strcasecmp(what, "deep"))
        c = "@Cleaning=2ALL\n";
      else
        fprintf(stderr, "WARNING: commandtopro10: \"Clean %s\" not supported (all, deep)\n",
                printable(what, shown));
    } else if (!strcasecmp(p, "PrintSelfTestPage")) {
      c = "@TestPrint=NozzleCheck\n";
    } else if (!strcasecmp(p, "ReportLevels")) {
      fputs("INFO: commandtopro10: ink levels come from the printer over IPP\n", stderr);
    } else {
      fprintf(stderr, "ERROR: commandtopro10: unknown command \"%s\"\n", printable(p, shown));
      status = 1;
    }
    for (int i = 0; c && i < n; i++)
      if (cmds[i] == c)
        c = NULL;                                 /* each command once */
    if (c && n < (int)(sizeof cmds / sizeof *cmds))
      cmds[n++] = c;
  }
  if (fp != stdin)
    fclose(fp);
  if (!n)
    return status;

  char stamp[15], common[96];
  const char *fixed = getenv("PRO10_SETTIME");   /* used only if 14 digits */
  time_t now = time(NULL);
  struct tm *tm = localtime(&now);
  if (fixed && strlen(fixed) == 14 && strspn(fixed, "0123456789") == 14)
    memcpy(stamp, fixed, 15);
  else if (!tm || strftime(stamp, sizeof stamp, "%Y%m%d%H%M%S", tm) != 14)
    memcpy(stamp, "20000101000000", 15);
  fputs(XML_START, stdout);
  bjl("ControlMode=Driver\n$JobType=Mnt\n");
  snprintf(common, sizeof common, "ControlMode=Common\nSetTime=%s\n", stamp);
  bjl(common);
  for (int i = 0; i < n; i++) {
    fprintf(stderr, "INFO: Canon PRO-10: %s", cmds[i][1] == 'C' ? (cmds[i][10] == '2' ?
            "deep cleaning (about 2 to 3 minutes)\n" : "cleaning the print head (about 2 minutes)\n")
            : "printing a nozzle check pattern (load plain paper in the rear tray)\n");
    bjl(cmds[i]);
  }
  fputs(XML_END, stdout);
  fflush(stdout);
  return ferror(stdout) ? 1 : status;
}
