# SPDX-FileCopyrightText: Copyright © 2026 BBC
#
# SPDX-License-Identifier: BSD-3-Clause

from argparse import Namespace
from unittest import TestCase
import io
import xml.etree.ElementTree as ElementTree
from src.ttmlValidator import validate_ttml
from src.xmlChecks.ttXmlCheck import is_empty_document, emptyDocumentCheck
from src.validationLogging.validationCodes import ValidationCode
from src.validationLogging.validationLogger import ValidationLogger
from src.validationLogging.validationResult import ValidationResult, \
    ERROR, GOOD


class namedBuffer(io.BytesIO):
    name = 'test input'


def run_bbc_validation(ttml: str) -> tuple[int, str]:
    results_out = io.TextIOWrapper(
        buffer=namedBuffer(), encoding='utf-8', newline='\n')
    args = Namespace(
        ttml_in=namedBuffer(ttml.encode('utf-8')),
        results_out=results_out,
        csv=False,
        json=False,
        segment=False,
        segdur=3.84,
        segment_relative_timing=False,
        vertical=False,
        collate_more_than=0,
        flavour='bbc',
    )
    result = validate_ttml(args)
    results_out.seek(0)
    return result, results_out.read()


# The empty document from EBU Tech 3381, with and without the space
# before "/>".
EMPTY_DOCUMENTS = [
    '<tt xml:lang="" xmlns="http://www.w3.org/ns/ttml" />',
    '<tt xml:lang="" xmlns="http://www.w3.org/ns/ttml"/>',
]

NO_BODY_DOCUMENT = """<?xml version="1.0" encoding="UTF-8"?>
<tt xml:lang="en-GB"
    xmlns="http://www.w3.org/ns/ttml"
    xmlns:tts="http://www.w3.org/ns/ttml#styling"
    xmlns:ttp="http://www.w3.org/ns/ttml#parameter"
    xmlns:ttm="http://www.w3.org/ns/ttml#metadata"
    ttp:cellResolution="32 15" ttp:timeBase="media">
<head>
    <ttm:copyright>BBC</ttm:copyright>
    <styling>
        <style xml:id="s0" tts:fontSize="100%"
            tts:fontFamily="ReithSans, Arial, proportionalSansSerif, default"
            tts:lineHeight="120%"/>
    </styling>
    <layout>
        <region xml:id="r0" tts:origin="10% 10%" tts:extent="80% 80%"
            tts:displayAlign="after" tts:overflow="visible"/>
    </layout>
</head>
</tt>
"""


class testEmptyDocument(TestCase):
    maxDiff = None

    def test_is_empty_document(self):
        cases = [
            (EMPTY_DOCUMENTS[0], True),
            ('<tt xml:lang="en-GB" xmlns="http://www.w3.org/ns/ttml"/>', True),
            ('<tt xml:lang="" xmlns="http://www.w3.org/ns/ttml">\n</tt>',
             True),
            # xml:lang is required on tt
            ('<tt xmlns="http://www.w3.org/ns/ttml"/>', False),
            ('<tt xml:lang="" xmlns="http://www.w3.org/ns/ttml"><head/></tt>',
             False),
            ('<tt xml:lang="" xmlns="http://www.w3.org/ns/ttml">text</tt>',
             False),
            ('<tt xml:lang="" xmlns="http://www.w3.org/ns/ttml" '
             'xmlns:ttp="http://www.w3.org/ns/ttml#parameter" '
             'ttp:timeBase="media"/>', False),
            ('<tt xml:lang="" xmlns="urn:not:ttml"/>', False),
            ('<td xml:lang="" xmlns="http://www.w3.org/ns/ttml"/>', False),
        ]
        for ttml, expected in cases:
            with self.subTest(ttml=ttml):
                self.assertEqual(
                    is_empty_document(ElementTree.fromstring(ttml)), expected)

    def test_emptyDocumentCheck(self):
        tt_tag = '{http://www.w3.org/ns/ttml}tt'
        for ttml, valid, expected in [
            (EMPTY_DOCUMENTS[0], True, ValidationResult(
                status=GOOD,
                location=tt_tag,
                message='Document is the empty document defined in '
                        'EBU Tech 3381',
                code=ValidationCode.ebuttd_empty_document)),
            ('<tt xml:lang="" xmlns="http://www.w3.org/ns/ttml"><head/></tt>',
             False, ValidationResult(
                status=ERROR,
                location=tt_tag,
                message='Document is not the empty document defined in '
                        'EBU Tech 3381',
                code=ValidationCode.ebuttd_empty_document)),
        ]:
            with self.subTest(ttml=ttml):
                vr = ValidationLogger()
                self.assertEqual(
                    emptyDocumentCheck().run(
                        input=ElementTree.fromstring(ttml),
                        context={},
                        validation_results=vr),
                    valid)
                self.assertListEqual(vr, [expected])

    def test_empty_document_is_valid_ebuttd(self):
        for ttml in EMPTY_DOCUMENTS:
            with self.subTest(ttml=ttml):
                result, text = run_bbc_validation(ttml)
                self.assertEqual(result, 0, text)
                self.assertIn(
                    'Document is the empty document defined in EBU Tech 3381',
                    text)

    def test_empty_tt_with_other_attributes_still_needs_head(self):
        result, text = run_bbc_validation(
            '<tt xml:lang="en-GB" xmlns="http://www.w3.org/ns/ttml" '
            'xmlns:ttp="http://www.w3.org/ns/ttml#parameter" '
            'ttp:timeBase="media"/>')
        self.assertNotEqual(result, 0)
        self.assertIn('Found 0 head elements, expected 1', text)

    def test_document_without_body_is_valid_ebuttd(self):
        result, text = run_bbc_validation(NO_BODY_DOCUMENT)
        self.assertEqual(result, 0, text)
        self.assertNotIn('body elements, expected 1', text)
        self.assertIn('No body element found, no timed content to check',
                      text)
        # The head is still checked.
        self.assertIn('Unreferenced region element', text)
