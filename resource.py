# The COPYRIGHT file at the top level of this repository contains the full
# copyright notices and license terms.
from trytond.model import ModelSQL, ModelView, DeactivableMixin, fields, Unique, tree
from trytond.pool import Pool
from trytond.pyson import Bool, If, Eval, Greater
from trytond.transaction import Transaction
from trytond.modules.voyager import slugify


class GalateaTemplate(ModelSQL, ModelView):
    '''Galatea Template'''
    __name__ = 'galatea.template'
    _rec_name = 'filename'

    filename = fields.Char('Filename', required=True)
    # TODO: available = fields.Function(fields.Boolean())
    # TODO: path, theme or something to could have "collections" of templates
    allowed_models = fields.Many2Many('galatea.template-ir.model', 'template',
        'model', 'Allowed Models',
        help="The models compatible with this template, which instances can "
        "be associated with an uri that use this template.")
    parameters = fields.One2Many('galatea.template.parameter', 'template',
        'Parameters')

    @classmethod
    def __setup__(cls):
        super(GalateaTemplate, cls).__setup__()
        t = cls.__table__()

        cls._sql_constraints += [
            ('filename_uniq', Unique(t, t.filename),
                'The file name of the Galatea Template must be unique.'),
            ]


class GalateaTemplateParameter(ModelSQL, ModelView):
    'Galatea Template Parameter'
    __name__ = 'galatea.template.parameter'
    name = fields.Char('Name', required=True)
    variable = fields.Char('Variable', required=True)
    unique = fields.Boolean('Unique')
    required = fields.Boolean('Required')
    template = fields.Many2One('galatea.template', 'Template')
    type = fields.Selection([
            ('boolean', 'Boolean'),
            ('reference', 'Reference'),
            ('integer', 'Integer'),
            ('text', 'Text'),
            ], 'Type', required=True)
    allowed_models = fields.Many2Many('galatea.template.parameter-ir.model',
        'parameter', 'model', 'Allowed Models', states={
            'invisible': Eval('type') != 'reference',
            })

    @staticmethod
    def default_unique():
        return True


class GalateaTemplateModel(ModelSQL):
    'Galatea Template - Model'
    __name__ = 'galatea.template-ir.model'
    template = fields.Many2One('galatea.template', 'Galatea Template',
        ondelete='CASCADE', required=True)
    model = fields.Many2One('ir.model', 'Model', ondelete='CASCADE',
        required=True)


class GalateaTemplateParameterModel(ModelSQL):
    'Galatea Template Parameter - Model'
    __name__ = 'galatea.template.parameter-ir.model'
    parameter = fields.Many2One('galatea.template.parameter',
        'Galatea Template Parameter', ondelete='CASCADE', required=True)
    model = fields.Many2One('ir.model', 'Model', ondelete='CASCADE',
        required=True)


class GalateaUri(tree(), DeactivableMixin, ModelSQL, ModelView):
    '''Galatea Uri'''
    __name__ = 'galatea.uri'
    # _rec_name = 'uri'
    website = fields.Many2One('galatea.website', 'Website', required=True,
        ondelete='CASCADE')
    name = fields.Char('Name', translate=True, required=True)
    slug = fields.Char('Slug', translate=True, required=True)
    anchor = fields.Boolean('Is Anchor?')
    parent = fields.Many2One('galatea.uri', 'Parent', domain=[
            ('website', '=', Eval('website')),
            ])
    left = fields.Integer('Left', required=True)
    right = fields.Integer('Right', required=True)
    childs = fields.One2Many('galatea.uri', 'parent', 'Children')
    sequence = fields.Integer('Sequence')
    uri = fields.Function(fields.Char('URI'),
        'get_uri', searcher='search_uri')
    type = fields.Selection([
            ('content', 'Content'),
            ('internal_redirection', 'Internal Redirection'),
            ('external_redirection', 'External Redirection'),
            ], 'Type', required=True)
    template = fields.Many2One('galatea.template', 'Template', domain=[
            If(Bool(Eval('content_model')),
                ('allowed_models', 'in', [Eval('content_model')]),
                ()),
            ],
        states={
            'invisible': Eval('type') != 'content',
            'required': Eval('type') == 'content',
            })
    values = fields.One2Many('galatea.uri.value', 'uri', 'Values',
        states={
            'invisible': Eval('type') != 'content',
            })
    content = fields.Reference('Content', selection='get_content_types',
        states={
            'invisible': Eval('type') != 'content',
        })
    content_model = fields.Function(fields.Many2One('ir.model',
            'Content Model'),
        'on_change_with_content_model')
    internal_redirection = fields.Many2One('galatea.uri',
        'Internal Redirection', states={
            'invisible': Eval('type') != 'internal_redirection',
            'required': Eval('type') == 'internal_redirection',
            })
    external_redirection = fields.Char('External Redirection', translate=True,
        states={
            'invisible': Eval('type') != 'external_redirection',
            'required': Eval('type') == 'external_redirection',
            })
    redirection_code = fields.Selection([
            ('301', '301:'),
            ('302', '302:'),
            ('303', '303:'),
            ('305', '305:'),
            ('307', '307:'),
            ], 'Redirection Code', sort=False,
        states={
            'invisible': ~Eval('type').in_(['internal_redirection',
                    'external_redirection']),
            'required': Eval('type').in_(['internal_redirection',
                    'external_redirection']),
            })
    sitemap = fields.Boolean('Sitemap',
        help='Wether this URI should be visible in the sitemap or not.')

    @classmethod
    def __setup__(cls):
        super(GalateaUri, cls).__setup__()
        t = cls.__table__()
        cls._order = [
            ('sequence', 'ASC'),
            ('id', 'ASC'),
            ]
        cls._sql_constraints += [
            ('uri_uniq', Unique(t, t.parent, t.slug),
                'The URI (Parent + SLUG) of the Galatea URI must be unique.'),
            ]

    @staticmethod
    def default_sitemap():
        return True

    @staticmethod
    def default_website():
        Website = Pool().get('galatea.website')
        websites = Website.search([('active', '=', True)])
        if len(websites) == 1:
            return websites[0].id

    @staticmethod
    def default_left():
        return 0

    @staticmethod
    def default_right():
        return 0

    @staticmethod
    def default_sequence():
        return 1

    @staticmethod
    def default_type():
        return 'content'

    @staticmethod
    def default_redirection_code():
        return '303'

    @fields.depends('name', 'slug')
    def on_change_name(self):
        if self.name and not self.slug:
            self.slug = slugify(self.name)

    @fields.depends('template', 'values')
    def on_change_template(self):
        GalateaUriValue = Pool().get('galatea.uri.value')

        if self.template:
            values = []
            for parameter in self.template.parameters:
                value = GalateaUriValue()
                value.parameter = parameter
                values.append(value)
            self.values = values

    @fields.depends('slug')
    def on_change_slug(self):
        if self.slug:
            self.slug = slugify(self.slug)

    def get_uri(self, name):
        def _get_uri_recursive(uri):
            separator = '#' if uri.anchor else '/'
            if uri.parent:
                return _get_uri_recursive(uri.parent) + separator + uri.slug
            return separator + uri.slug

        uri = _get_uri_recursive(self)

        # not add website uri because chrome lost session in href that has the domain
        # if self.website.uri and self.website.uri != '/':
        #     uri = '%s%s' % (self.website.uri, uri)
        return uri

    def get_rec_name(self, name):
        if self.uri:
            return self.uri
        return '(%s)' % self.id

    @classmethod
    def search_rec_name(cls, name, clause):
        return ['OR',
            ('name',) + tuple(clause[1:]),
            ('slug',) + tuple(clause[1:]),
            ]

    @classmethod
    def search_uri(cls, name, clause):
        if (len(clause) == 3 and isinstance(clause[2], str)
                and len(clause[2].split('/')) > 1):
            # TODO: improve to find exactly slugs with anchor=True
            slugs = clause[2].replace('#', '/').split('/')
            domain = [
                ('slug', clause[1], slugs.pop()),
                ]
            prefix = 'parent.'
            while slugs:
                domain.append((prefix + 'slug', clause[1], slugs.pop()))
                prefix += 'parent.'
            return domain
        return [
            ('slug',) + tuple(clause[1:]),
            ('parent', '=', None),
            ]

    @property
    def alternate_uris(self, lang_codes=None):
        pool = Pool()
        Lang = pool.get('ir.lang')

        if not lang_codes:
            langs = Lang.search([
                    ('translatable', '=', True),
                    ])
            lang_codes = [l.code for l in langs]

        current_lang = Transaction().context['language']
        alternate_uris = {}
        for lang_code in lang_codes:
            if lang_code == current_lang:
                continue
            with Transaction().set_context(language=lang_code):
                alternate_uris[lang_code] = self.__class__(self.id).uri
        return alternate_uris

    @fields.depends('template')
    def get_content_types(self):
        result = [(None, '')]
        if self.template:
            result += [(m.name, m.string) for m in self.template.allowed_models]
        return result

    @fields.depends('content')
    def on_change_with_content_model(self, name=None):
        pool = Pool()
        Model = pool.get('ir.model')
        if self.content:
            if isinstance(self.content, ModelSQL):
                res = Model.search([
                        ('name', '=', self.content.__class__.__name__),
                        ])
                if res:
                    return res[0].id

    @property
    def breadcrumb(self):
        if self.parent:
            res = self.parent.breadcrumb()
        else:
            res = []
        res.append(self)
        return res

    def get(self, name):
        res = []
        for value in self.values:
            parameter = value.parameter
            if parameter.variable == name:
                if parameter.unique == True:
                    return value.get_value()
                res.append(value.get_value())
        if not res:
            for parameter in self.template.parameters:
                if parameter.variable == name:
                    if parameter.unique:
                        return
                    else:
                        return []
            raise AttributeError('URI "%s" has no attribute "%s"' % (
                    self.rec_name, name))
        return res

    def __getattr__(self, name):
        'Return the value of the parameter with the variable name given if '
        'it does not exist already as a field. This allows us to acces values '
        'as if they were fields (ie: uri.my_variable.content)'
        try:
            return super().__getattr__(name)
        except AttributeError:
            if name == 'template':
                raise
            for parameter in self.template.parameters:
                if parameter.variable == name:
                     return self.get(name)
            raise

class GalateaUriValue(ModelSQL, ModelView):
    'Galatea Uri Value'
    __name__ = 'galatea.uri.value'
    uri = fields.Many2One('galatea.uri', 'URI', required=True)
    parameter = fields.Many2One('galatea.template.parameter', 'Parameter',
        required=True, domain=[
            ('template', '=', Eval('template'))
        ])
    type = fields.Function(fields.Selection([
            ('boolean', 'Boolean'),
            ('reference', 'Reference'),
            ('integer', 'Integer'),
            ('text', 'Text'),
            ], 'Type'),'get_type')
    content = fields.Reference('Content', selection='get_content_types',
        states={
            'invisible': Eval('type') != 'reference'
            })
    template = fields.Function(fields.Many2One('galatea.template', 'Template'),
            'on_change_with_template')
    boolean = fields.Boolean('Boolean', states={
            'invisible': Eval('type') != 'boolean',
            })
    integer = fields.Integer('Integer', states={
            'invisible': Eval('type') != 'integer',
            })
    text = fields.Text('Text', states={
            'invisible': Eval('type') != 'text',
            })

    @fields.depends('parameter')
    def get_content_types(self):
        result = [(None, '')]
        if self.parameter:
            result += [(m.name, m.string) for m in self.parameter.allowed_models]
        return result

    @fields.depends('_parent_uri.id', 'uri')
    def on_change_with_template(self, name=None):
        return self.uri.template.id if self.uri else None

    @classmethod
    def get_type(cls, values, name):
        result = {}.fromkeys([x.id for x in values])
        for value in values:
            result[value.id] = value.parameter.type
        return result

    def get_value(self):
        if self.type == 'reference':
            return self.content
        else:
            return getattr(self, self.type)

    def get_rec_name(self, name):
        parts = []
        if self.uri:
            parts.append(self.uri.rec_name)
        if self.parameter:
            parts.append(self.parameter.rec_name)
        return ' — '.join(parts) or super().get_rec_name(name)

    @classmethod
    def search_rec_name(cls, name, clause):
        operator = 'AND' if clause[1].startswith(('!', 'not ')) else 'OR'
        return [operator,
            ('uri.rec_name', *clause[1:]),
            ('parameter.rec_name', *clause[1:]),
            ]

class GalateaVisiblePage(ModelSQL, ModelView):
    '''Galatea Visible Page'''

    # TODO: it should be "title"
    name = fields.Char('Title', translate=True,
        required=True)
    canonical_uri = fields.Many2One('galatea.uri', 'Canonical URI',
        required=True, domain=[
            # TODO: fail with tag websites functional field
            # ('website', 'in', Eval('websites')),
            ('type', '=', 'content'),
            # This domain clause must to be added in setup() of each subclass
            # ('template.allowed_models.name', 'in', ['galatea.blog.post']),
            ],
        states={
            'required': Greater(Eval('id', -1), 0),
            'invisible': ~Greater(Eval('id', -1), 0),
            })
    slug = fields.Function(fields.Char('Slug', translate=True, required=True),
        'on_change_with_slug', setter='set_canonical_uri_field',
        searcher='search_canonical_uri_field')
    slug_langs = fields.Function(
        fields.Dict(None, 'Slug Langs'), 'get_slug_langs')
    template = fields.Function(fields.Many2One('galatea.template', 'Template',
            required=True),
        'on_change_with_template', setter='set_canonical_uri_field',
        searcher='search_canonical_uri_field')
    uris = fields.One2Many('galatea.uri', 'content', 'URIs', readonly=True)
    uri = fields.Function(fields.Many2One('galatea.uri', 'URI'),
        'get_uri', searcher='search_uri')
    uri_langs = fields.Function(
        fields.Dict(None, 'URI Langs'), 'get_uri_langs')
    # TODO: maybe websites should be a searchable functional field as sum of
    # canonical_uri/uris website field
    # websites = fields.Many2Many('galatea.cms.article-galatea.website',
    #     'article', 'website', 'Websites', required=True,
    #     help='Tutorial will be available in those websites')
    visibility = fields.Selection([
            ('public', 'Public'),
            ('register', 'Register'),
            ('manager', 'Manager'),
            ], 'Visibility', required=True)
    # TODO: extend getter/setter/searcher to all uris (is active is some uri is
    # active)
    active = fields.Function(fields.Boolean('Active',
            help='Dissable to not show this content.'),
        'get_active', setter='set_canonical_uri_field',
        searcher='search_canonical_uri_field')
    # TODO: move here also the "SEO" fields? (metatitle/description/keywords)

    @classmethod
    def __setup__(cls):
        super(GalateaVisiblePage, cls).__setup__()

        uri_domain_clause = ('template.allowed_models.name', 'in',
            [cls.__name__]),
        for clause in cls.canonical_uri.domain:
            if isinstance(clause, tuple) and clause == uri_domain_clause:
                break
        else:
            cls.canonical_uri.domain.append(uri_domain_clause)

    @fields.depends('name', 'slug')
    def on_change_name(self):
        if self.name and not self.slug:
            self.slug = slugify(self.name)

    @fields.depends('canonical_uri')
    def on_change_with_slug(self, name=None):
        if self.canonical_uri:
            return self.canonical_uri.slug

    @fields.depends('canonical_uri')
    def on_change_with_template(self, name=None):
        if self.canonical_uri and self.canonical_uri.template:
            return self.canonical_uri.template.id

    @classmethod
    def set_canonical_uri_field(cls, records, name, value):
        pool = Pool()
        Uri = pool.get('galatea.uri')
        Uri.write([r.canonical_uri for r in records if r.canonical_uri], {
                name: value,
                })

    @classmethod
    def search_canonical_uri_field(cls, name, clause):
        domain = [
            ('canonical_uri.%s' % name,) + tuple(clause[1:]),
            ]
        if clause == ['active', '=', False]:
            domain = [
                'OR',
                domain,
                [('canonical_uri', '=', None)],
                ]
        return domain

    def get_slug_langs(self, name):
        '''Slug from all languages actives'''
        pool = Pool()
        Lang = pool.get('ir.lang')
        Model = pool.get(self.__name__)

        langs = Lang.search([
            ('active', '=', True),
            ('translatable', '=', True),
            ])

        slugs = {}
        for lang in langs:
            with Transaction().set_context(language=lang.code):
                m, = Model.read([self.id], ['slug'])
                slugs[lang.code] = m['slug']
        return slugs

    def get_uri_langs(self, name):
        '''Canonical URI from all languages actives'''
        pool = Pool()
        Lang = pool.get('ir.lang')
        Model = pool.get(self.__name__)

        langs = Lang.search([
            ('active', '=', True),
            ('translatable', '=', True),
            ])

        slugs = {}
        for lang in langs:
            with Transaction().set_context(language=lang.code):
                m, = Model.read([self.id], ['uri.uri'])
                slugs[lang.code] = m['uri.']['uri']
        return slugs

    def get_uri(self, name):
        context = Transaction().context
        if context.get('website', False):
            for uri in self.uris:
                if uri.website.id == context['website']:
                    return uri.id
        return self.canonical_uri.id

    @classmethod
    def search_uri(cls, name, clause):
        context = Transaction().context
        if context.get('website', False):
            # TODO: is it better and If()?
            return [
                ['OR', [
                    ('canonical_uri',) + tuple(clause[1:]),
                    ('website', '=', context['website']),
                    ], [
                    ('uris',) + tuple(clause[1:]),
                    ('website', '=', context['website']),
                    ]],
                ]
        return [
            ['OR', [
                ('canonical_uri',) + tuple(clause[1:]),
                ], [
                ('uris',) + tuple(clause[1:]),
                ]],
            ]

    # @classmethod
    # def default_websites(cls):
    #     Website = Pool().get('galatea.website')
    #     websites = Website.search([('active', '=', True)])
    #     return [w.id for w in websites]

    @staticmethod
    def default_visibility():
        return 'public'

    @staticmethod
    def default_active():
        return True

    def get_active(self, name):
        if self.canonical_uri and self.canonical_uri.active:
            return True
        return any(u.active for u in self.uris)

    @classmethod
    def create(cls, vlist):
        pool = Pool()
        Uri = pool.get('galatea.uri')
        Website = Pool().get('galatea.website')

        vlist = [x.copy() for x in vlist]
        for vals in vlist:
            if not vals.get('canonical_uri'):
                assert vals.get('slug')
                if not vals.get('websites'):
                    websites = Website.search([])
                    if websites:
                        vals['websites'] = [[u'add', [w.id for w in websites]]]
                assert vals.get('websites')
                uri_vals = cls.calc_uri_vals(vals)
                uri, = Uri.create([uri_vals])
                vals['canonical_uri'] = uri.id
        new_records = super(GalateaVisiblePage, cls).create(vlist)

        uri_args = []
        for record in new_records:
            if not record.canonical_uri.content:
                uri_args.extend(([record.canonical_uri], {
                        'content': str(record),
                        }))
        if uri_args:
            Uri.write(*uri_args)
        return new_records

    @classmethod
    def calc_uri_vals(cls, record_vals):
        website_id = [websites
            for action, websites in record_vals['websites']
            if action == 'add'][0][0]
        return {
            'website': website_id,
            # 'parent': ,
            'name': record_vals['name'],
            'slug': record_vals['slug'],
            'type': 'content',
            # 'template': ,
            'active': record_vals.get('active', cls.default_active()),
            }

    @classmethod
    def copy(cls, records, default=None):
        Uri = Pool().get('galatea.uri')

        if default is None:
            default = {}
        default = default.copy()

        new_records = []
        for record in records:
            default['canonical_uri'], = Uri.copy([record.canonical_uri], {
                    'slug': '%s-copy' % record.slug,
                    })
            new_records += super(GalateaVisiblePage, cls).copy([record],
                default=default)
        return new_records

    @classmethod
    def write(cls, records, values, *args):
        pool = Pool()
        Uri = pool.get('galatea.uri')

        actions = iter((records, values) + args)
        uri_args = []
        for records, values in zip(actions, actions):
            if values.get('canonical_uri'):
                canonical_uri = Uri(values['canonical_uri'])
                canonical_uri.content = records[0]
                canonical_uri.save()
            if 'name' in values:
                uri_todo = []
                for record in records:
                    if record.canonical_uri.name == record.name:
                        uri_todo.append(record.canonical_uri)
                    for uri in record.uris:
                        if uri.name == record.name and uri not in uri_todo:
                            uri_todo.append(uri)
                if uri_todo:
                    # What happens if canonical_uri and name change?
                    uri_args.append(uri_todo)
                    uri_args.append({
                            'name': values['name'],
                            })

        super(GalateaVisiblePage, cls).write(records, values, *args)
        if uri_args:
            Uri.write(*uri_args)

    @classmethod
    def delete(cls, pages):
        pool = Pool()
        Uri = pool.get('galatea.uri')

        uris_to_delete = set()
        for page in pages:
            uris_to_delete.add(page.canonical_uri)
            for uri in page.uris:
                uris_to_delete.add(uri)
        super(GalateaVisiblePage, cls).delete(pages)
        Uri.delete(list(uris_to_delete))
