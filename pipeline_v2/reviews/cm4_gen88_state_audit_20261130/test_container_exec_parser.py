"""Regression for Modal's Click parser before it forwards hash code to a task.

These tests parse the real installed Modal 1.5.3 command but never invoke its
callback, create a client, contact Modal, or execute anything in a container.
"""
from unittest import TestCase,main

from click.exceptions import NoSuchOption
from modal.cli.container import exec as container_exec_command

class ContainerExecParserTests(TestCase):
    def test_archived_cli2_argv_survives_real_click_parser(self):
        script=(
            'import json\n'
            'quote = "a quoted value with -- and -I"\n'
            'print({"literal": quote, "unicode": "tôi đã sẵn sàng"})\n'
        )

        # Historical CLI2 shape. Current probe uses SDK PIPE capture instead.
        argv=('container','exec','--no-pty','ta-01M8NW242WJXWMQ8TFH95P6VFR','--',
              'python','-I','-S','-B','-c',script)
        context=container_exec_command.make_context(
            'exec',list(argv[2:]),resilient_parsing=False)
        self.assertIs(context.params['pty'],False)
        self.assertEqual(context.params['container_id'],'ta-01M8NW242WJXWMQ8TFH95P6VFR')
        self.assertEqual(context.params['command'],
            ('python','-I','-S','-B','-c',script))
        self.assertEqual(context.params['command'][-1].encode('utf-8'),script.encode('utf-8'))

    def test_missing_separator_reproduces_reported_click_failure(self):
        # This is the previous production argv shape: Python's -I becomes an
        # option to `modal container exec` and fails before the command callback.
        old_invocation=(
            'container','exec','--no-pty','ta-oldcontainer','python','-I','-S','-B','-c',
            'print("hash", "--literal")\n'
        )
        with self.assertRaisesRegex(NoSuchOption,"No such option '-I'"):
            container_exec_command.make_context(
                'exec',list(old_invocation[2:]),resilient_parsing=False)


if __name__=='__main__':
    main()
