# section 15172
FAMILY = "relay-grant-words"
#
# The feedback logs that a relayed Grant line is read against. One home: the logs are built here, once, the first time a
# case names RELAY_CFG (lazy_fixture). The relay-grant-words cases (section 43517) read them, and so do the lane and brief
# cases that carry a relayed Grant line (sections 15173 and 43300). Those load before 43517, so this section loads before
# them, and their import-time cases can name the sender and its folder. Each owner message goes into a log through
# local_time.save_message, the one writer of the feedback log.

RELAY_SENDER = "relaysender01"                # the sending session: the payload's session_id names its log
RELAY_OTHER = "relayother01"                  # another session, whose log holds words the sender may not borrow
RELAY_EMPTY = "relaynolog01"                  # a sending session with no log at all
RELAY_BROKEN = "relaybroken01"                # a sending session whose log cannot be read: its path is a folder
RELAY_LONG = "relaylong01"                    # a sending session whose log is full size: 300 owner messages
RELAY_WORDS = "relaywords01"                  # a sending session whose log holds the whole-match messages below
RELAY_CFG = os.path.join(ROOT, "relay-cfg")   # the config dir; its handoffs folder holds the logs
RELAY_VERIFIED_LINE = "2026-11-10 13:19 CST (UTC-06:00)"        # the heading stamp of the first owner message
RELAY_VERIFIED_LINE_LATER = "2026-11-10 14:02 CST (UTC-06:00)"  # the heading stamp of the second owner message
OWNER_GO = "go ahead and merge PR 12"
OWNER_HOLD = "hold the lane until I say so"
OTHER_GO = "go ahead and merge PR 13"
OWNER_LAST = "merge PR 14 after the review"  # the last of the full-size log, so a read that stops early misses it
LONG_LOG_FILLER = 299                         # with OWNER_LAST, the full-size log holds 300 owner messages
WORDS_FRAGMENT = "do not merge PR 12 until I say so"  # a fragment of it, such as "merge PR 12", is no whole message
WORDS_SPLIT = "Please go ahead\nand merge PR 15 today"  # two lines: quoted on one line, the break reads as a space
WORDS_LINE = "Hold the lane for now\nand merge PR 16 after CI passes"  # its second line is a whole logged line
WORDS_LOWER = "go ahead and merge PR 17"      # lowercase in the log, quoted with a capital first letter


def save_log_message(path, stamp, text):
    """One owner message into a log, through local_time.save_message, the one writer of the feedback log."""
    err = local_time.save_message(path, stamp, text)
    if err is not None:
        raise RuntimeError("relay fixture: the feedback log write failed: %s" % err)


def build_relay_logs():
    """The sender's log holds two owner messages, another session's log holds one, the full-size sender's log holds
    300, the broken sender's log path is a folder, and the words sender's log holds the four whole-match messages."""
    with hu_config(RELAY_CFG):
        sender, other, broken, long_log, words = [local_time.inbox_paths(sid)[0]
                                                  for sid in (RELAY_SENDER, RELAY_OTHER, RELAY_BROKEN, RELAY_LONG,
                                                              RELAY_WORDS)]
    save_log_message(sender, RELAY_VERIFIED_LINE, OWNER_GO)
    save_log_message(sender, RELAY_VERIFIED_LINE_LATER, OWNER_HOLD)
    save_log_message(other, RELAY_VERIFIED_LINE, OTHER_GO)
    for i in range(LONG_LOG_FILLER):
        save_log_message(long_log, RELAY_VERIFIED_LINE, "note %03d on the lane queue" % i)
    save_log_message(long_log, RELAY_VERIFIED_LINE_LATER, OWNER_LAST)
    save_log_message(words, RELAY_VERIFIED_LINE, WORDS_FRAGMENT)
    save_log_message(words, RELAY_VERIFIED_LINE, WORDS_SPLIT)
    save_log_message(words, RELAY_VERIFIED_LINE_LATER, WORDS_LINE)
    save_log_message(words, RELAY_VERIFIED_LINE_LATER, WORDS_LOWER)
    os.makedirs(broken, exist_ok=True)


lazy_fixture([RELAY_CFG], build_relay_logs)
