from odoo import http, fields
from odoo.http import request
from ..utils.responses import SuccessResponse, ErrorResponse, StatusCode, ApiMessageResponse
from ..services.product_services import ProductService
from ..utils.decorators import optional_auth
from ..utils.auth import get_user


class MobileProductAPIController(http.Controller):

    @http.route('/api/products', type='http', auth='public', methods=['GET'], csrf=False, cors='*')
    @optional_auth("access")
    def mobile_products(self, **kwargs):
        """
        Mobile-optimized product API with correct price calculation
        """
        try:
            PS: ProductService = ProductService(request)
            # Validate and parse parameters
            lang = kwargs.get('lang', 'en_US')
            currency = kwargs.get('currency', 'SYP')
            page = max(1, int(kwargs.get('page', 1)))
            per_page = min(100, max(1, int(kwargs.get('per_page', 20))))
            search_query = kwargs.get('q', '').strip()
            category_id = kwargs.get('category')
            in_stock = kwargs.get('in_stock', 'true').lower() == 'true'
            price_min = float(kwargs['price_min']) if kwargs.get('price_min') else None
            price_max = float(kwargs['price_max']) if kwargs.get('price_max') else None

            user = None
            if request.httprequest.headers.get("Authorization"):
                _user = request.token_payload
                user = get_user(request.env, _user['sub'])
                if isinstance(user, ErrorResponse):
                    return user.to_response()

            # Prepare domain
            domain = PS.prepare_product_domain(
                search_query,
                category_id,
                in_stock,
                price_min=price_min,
                price_max=price_max
            )

            if user and hasattr(user, 'lang'):
                lang = user.lang

            print(currency.name)
            # Prepare context
            context = {
                'lang': lang,
                'display_default_code': False,
                'bin_size': True,
                'force_price_recomputation': True,
                'force_translation': True
            }
            # Handle currency and pricelist
            pricelist = PS.get_pricelist_for_currency(currency.name)
            if pricelist:
                context['pricelist'] = pricelist.id

            # Get products with pagination
            products, total_products = PS.get_products_with_pagination(
                domain, context, page, per_page
            )

            # Prepare response
            return PS.prepare_success_response(
                products, pricelist, context, page, per_page, total_products, user
            )

        except ValueError as e:
            return ErrorResponse(
                status_code=StatusCode.BAD_REQUEST,
                message=ApiMessageResponse.INVALID_DATA.value[1],
                errors={'parameters': str(e)}
            ).to_response()
        except Exception as e:
            print(str(e))
            return ErrorResponse(
                status_code=StatusCode.INTERNAL_SERVER_ERROR,
                message=ApiMessageResponse.SERVER_ERROR.value[1],
                errors={'server': str(e)}
            ).to_response()

    @http.route('/api/products/<int:product_id>',
                type='http', auth='public', methods=['GET'], csrf=False, cors='*')
    @optional_auth("access")
    def get_product_by_id(self, product_id, **kwargs):
        """
        Get detailed product information by ID
        ---
        Parameters:
        - product_id (required): Integer - ID of the product
        - lang: String - Language code (default: en_US)
        - include_variants: Boolean - Include full variant details (default: true)
        - include_attributes: Boolean - Include product attributes (default: true)
        """
        try:
            PS: ProductService = ProductService(request)

            # Parse parameters with defaults
            lang = kwargs.get('lang', 'en_US')
            currency = kwargs.get('currency', 'SYP')
            include_variants = str(kwargs.get('include_variants', 'true')).lower() == 'true'
            include_attributes = str(kwargs.get('include_attributes', 'true')).lower() == 'true'
            include_related = str(kwargs.get('include_related', 'true')).lower() == 'true'

            # Get user if Authorization header exists
            user = None
            if request.httprequest.headers.get("Authorization"):
                _user = request.token_payload
                user = get_user(request.env, _user['sub'])
                if isinstance(user, ErrorResponse):
                    return user.to_response()
                if hasattr(user, 'lang'):
                    lang = user.lang

            # Get the product, singleton safe
            product = request.env['product.template'].with_context(lang=lang).sudo().browse(product_id)
            if not product.exists() or not product.is_published or not product.sale_ok:
                return ErrorResponse(
                    message=ApiMessageResponse.RECORD_NOT_FOUND.to_dict()['message'],
                    status=ApiMessageResponse.RECORD_NOT_FOUND.to_dict()['status'],
                    status_code=StatusCode.NOT_FOUND,
                    errors={'product_id': 'Product not found or unavailable'}
                ).to_response()

            # Prepare context
            context = {
                'lang': lang,
                'display_default_code': False,
                'bin_size': True,
                'force_price_recomputation': True,
                'force_translation': True
            }

            # Get pricelist safely (singleton)
            pricelist = PS.get_pricelist_for_currency(currency)
            if pricelist:
                if len(pricelist) > 1:  # ensure singleton
                    pricelist = pricelist[0]
                context['pricelist'] = pricelist.id

            # Prepare product data
            product_data = PS._prepare_product_data(
                products=product,
                pricelist=pricelist,
                context=context,
                user=user
            )

            # Remove variants if not requested
            if not include_variants:
                product_data.pop('variants', None)
                product_data.pop('has_variants', None)

            # Remove attributes if not requested
            if not include_attributes:
                product_data.pop('attributes', None)
                for variant in product_data.get('variants', []):
                    variant.pop('attributes', None)

            # Add related products if requested
            if include_related:
                product_data['related_products'] = PS._get_related_products(product, lang, pricelist)

            return SuccessResponse(
                message=ApiMessageResponse.SUCCESS.value[1],
                status=ApiMessageResponse.SUCCESS.value[0],
                data=product_data
            ).to_response()

        except ValueError as e:
            return ErrorResponse(
                message=ApiMessageResponse.INVALID_DATA.value[1],
                status=ApiMessageResponse.INVALID_DATA.value[0],
                errors={'error': str(e)}
            ).to_response()
        except Exception as e:
            return ErrorResponse(
                message=ApiMessageResponse.SERVER_ERROR.value[1],
                status=ApiMessageResponse.SERVER_ERROR.value[0],
                errors={'error': str(e)}
            ).to_response()

    @http.route('/api/categories', type='http', auth='public', methods=['GET'], csrf=False, cors='*')
    @optional_auth("access")
    def get_categories(self, **kwargs):
        """
        Get all e-commerce categories with hierarchical structure
        """
        try:
            PS: ProductService = ProductService(request)
            # Parse parameters
            lang = kwargs.get('lang', request.env.context.get('lang', 'en_US'))

            user = None
            if request.httprequest.headers.get("Authorization"):
                _user = request.token_payload
                user = get_user(request.env, _user['sub'])
                if isinstance(user, ErrorResponse):
                    return user.to_response()

            if user and hasattr(user, 'lang'):
                lang = user.lang

            domain = []

            context = {
                'lang': lang,
                'display_default_code': False,
                'bin_size': True,
                'force_price_recomputation': True,
                'force_translation': True
            }

            # Get categories with language context
            categories = request.env['product.public.category'].with_context(context).sudo().search(domain)

            # Prepare hierarchical data
            category_data = PS._prepare_category_data(categories, context)

            return SuccessResponse(
                message=ApiMessageResponse.SUCCESS.value[1],
                status_code=StatusCode.SUCCESS,
                data=category_data
            ).to_response()

        except Exception as e:
            print(str(e))
            return ErrorResponse(
                status_code=StatusCode.INTERNAL_SERVER_ERROR,
                message=ApiMessageResponse.SERVER_ERROR.value[1],
                errors={'server': str(e)}
            ).to_response()

    @http.route('/api/categories/<int:category_id>',
                type='http', auth='public', methods=['GET'], csrf=False, cors='*')
    @optional_auth("access")
    def get_category_by_id(self, category_id, **kwargs):
        """
        Get specific category by ID with complete details
        ---
       Parameters:
        - category_id (required): Integer - ID of the category
        - page: Integer - Page number (default: 1)
        - per_page: Integer - Items per page (default: 12, max: 50)
        - lang: String - Language code (default: en_US)
        - price_min: Float - Minimum price filter
        - price_max: Float - Maximum price filter
        - in_stock: Boolean - Only show in-stock products (default: false)
        """
        try:
            PS: ProductService = ProductService(request)
            # Validate and parse parameters
            lang = kwargs.get('lang', request.env.context.get('lang', 'en_US'))
            currency = kwargs.get('currency', 'SYP')
            page = max(1, int(kwargs.get('page', 1)))
            per_page = min(50, max(1, int(kwargs.get('per_page', 12))))
            price_min = float(kwargs['price_min']) if kwargs.get('price_min') else None
            price_max = float(kwargs['price_max']) if kwargs.get('price_max') else None
            in_stock = kwargs.get('in_stock', 'false').lower() == 'true'
            include_products = kwargs.get('include_products', 'false').lower() == 'true'

            user = None
            if request.httprequest.headers.get("Authorization"):
                _user = request.token_payload
                user = get_user(request.env, _user['sub'])
                if isinstance(user, ErrorResponse):
                    return user.to_response()

            if user and hasattr(user, 'lang'):
                lang = user.lang

            context = {
                'lang': lang,
                'display_default_code': False,
                'bin_size': True,
                'force_price_recomputation': True,
                'force_translation': True
            }
            # Handle currency and pricelist
            pricelist = PS.get_pricelist_for_currency(currency)

            # Get the category with language context
            category = request.env['product.public.category'].with_context(context) \
                .sudo().browse(category_id)

            if not category.exists():
                return ErrorResponse(
                    status_code=StatusCode.NOT_FOUND,
                    message=ApiMessageResponse.RECORD_NOT_FOUND.value[1],
                    errors={'category_id': 'Category not found'}
                ).to_response()

            # Prepare category data with recursive children
            category_data = PS.prepare_single_category_data(category, context)
            # Add products if requested
            if include_products:
                # Get products with pagination and filters
                category_product_data = PS.get_category_products(
                    category_id=category.id,
                    context=context,
                    pricelist=pricelist,
                    page=page,
                    per_page=per_page,
                    price_min=price_min,
                    price_max=price_max,
                    in_stock=in_stock,
                    user=user
                )

                category_data.update({
                    "product_count": category_product_data['total'],
                    "products": category_product_data['items'],
                    "pagination": category_product_data['pagination'],
                })

            return SuccessResponse(
                message=ApiMessageResponse.SUCCESS.value[1],
                data=category_data
            ).to_response()

        except ValueError as e:
            return ErrorResponse(
                status_code=StatusCode.BAD_REQUEST,
                message=ApiMessageResponse.INVALID_DATA.value[1],
                status=ApiMessageResponse.INVALID_DATA.value[0],
                errors={'error': str(e)}
            ).to_response()
        except Exception as e:
            return ErrorResponse(
                status_code=StatusCode.INTERNAL_SERVER_ERROR,
                message=ApiMessageResponse.SERVER_ERROR.value[1],
                status=ApiMessageResponse.SERVER_ERROR.value[0],
                errors={'error': str(e)}
            ).to_response()


