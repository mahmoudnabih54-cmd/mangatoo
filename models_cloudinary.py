"""
Cloudinary account management models
Support for multiple Cloudinary accounts with automatic switching
"""

from app import db
from datetime import datetime, timedelta
import logging
from sqlalchemy import desc


class CloudinaryAccount(db.Model):
    """Model for managing multiple Cloudinary accounts"""
    __tablename__ = 'cloudinary_accounts'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)  # Account display name
    cloud_name = db.Column(db.String(100), nullable=False, unique=True)
    api_key = db.Column(db.String(100), nullable=False)
    api_secret = db.Column(db.String(100), nullable=False)
    
    # Usage tracking
    storage_used_mb = db.Column(db.Float, default=0.0)  # Current storage usage in MB
    storage_limit_mb = db.Column(db.Float, default=25600.0)  # 25GB default limit
    bandwidth_used_mb = db.Column(db.Float, default=0.0)  # Monthly bandwidth usage
    bandwidth_limit_mb = db.Column(db.Float, default=25600.0)  # Monthly bandwidth limit
    transformations_used = db.Column(db.Integer, default=0)  # Monthly transformations
    transformations_limit = db.Column(db.Integer, default=25000)  # Monthly transformations limit
    
    # Account status
    is_active = db.Column(db.Boolean, default=True)  # Account is active
    is_primary = db.Column(db.Boolean, default=False)  # Primary account (first to use)
    priority_order = db.Column(db.Integer, default=0)  # Priority order for switching
    
    # Plan information
    plan_type = db.Column(db.String(50), default='free')  # free, paid_plus, advanced, etc.
    plan_expires = db.Column(db.DateTime)  # Plan expiration date
    
    # Usage reset dates
    last_bandwidth_reset = db.Column(db.DateTime, default=datetime.utcnow)
    last_transformations_reset = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Metadata
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_used_at = db.Column(db.DateTime)  # Last time this account was used for upload
    
    # Notes and configuration
    notes = db.Column(db.Text)  # Admin notes about this account
    auto_switch_enabled = db.Column(db.Boolean, default=True)  # Enable automatic switching
    
    @property
    def storage_usage_percentage(self):
        """Calculate storage usage percentage"""
        if self.storage_limit_mb <= 0:
            return 0
        return min((self.storage_used_mb / self.storage_limit_mb) * 100, 100)
    
    @property
    def bandwidth_usage_percentage(self):
        """Calculate bandwidth usage percentage"""
        if self.bandwidth_limit_mb <= 0:
            return 0
        return min((self.bandwidth_used_mb / self.bandwidth_limit_mb) * 100, 100)
    
    @property
    def transformations_usage_percentage(self):
        """Calculate transformations usage percentage"""
        if self.transformations_limit <= 0:
            return 0
        return min((self.transformations_used / self.transformations_limit) * 100, 100)
    
    @property
    def is_near_storage_limit(self):
        """Check if account is near storage limit (>85%)"""
        return self.storage_usage_percentage > 85
    
    @property
    def is_storage_full(self):
        """Check if account has reached storage limit (>95%)"""
        return self.storage_usage_percentage > 95
    
    @property
    def is_usable(self):
        """Check if account can be used for new uploads"""
        return (self.is_active and 
                not self.is_storage_full and 
                self.bandwidth_usage_percentage < 95 and 
                self.transformations_usage_percentage < 95)
    
    def update_usage_stats(self, storage_mb=None, bandwidth_mb=None, transformations=None):
        """Update usage statistics"""
        if storage_mb is not None:
            self.storage_used_mb = max(0, storage_mb)
        if bandwidth_mb is not None:
            self.bandwidth_used_mb = max(0, bandwidth_mb)
        if transformations is not None:
            self.transformations_used = max(0, transformations)
        
        self.updated_at = datetime.utcnow()
        db.session.commit()
        
        logging.info(f"Updated Cloudinary account {self.name} usage: "
                    f"Storage: {self.storage_used_mb:.1f}MB, "
                    f"Bandwidth: {self.bandwidth_used_mb:.1f}MB, "
                    f"Transformations: {self.transformations_used}")
    
    def reset_monthly_usage(self):
        """Reset monthly usage counters if needed"""
        now = datetime.utcnow()
        
        # Reset bandwidth if more than 30 days passed
        if (now - self.last_bandwidth_reset).days >= 30:
            self.bandwidth_used_mb = 0
            self.last_bandwidth_reset = now
            
        # Reset transformations if more than 30 days passed
        if (now - self.last_transformations_reset).days >= 30:
            self.transformations_used = 0
            self.last_transformations_reset = now
            
        db.session.commit()
    
    def mark_as_used(self):
        """Mark account as recently used"""
        self.last_used_at = datetime.utcnow()
        db.session.commit()
    
    def to_dict(self):
        """Convert to dictionary for JSON responses"""
        return {
            'id': self.id,
            'name': self.name,
            'cloud_name': self.cloud_name,
            'storage_used_mb': self.storage_used_mb,
            'storage_limit_mb': self.storage_limit_mb,
            'storage_usage_percentage': self.storage_usage_percentage,
            'bandwidth_usage_percentage': self.bandwidth_usage_percentage,
            'transformations_usage_percentage': self.transformations_usage_percentage,
            'is_active': self.is_active,
            'is_primary': self.is_primary,
            'is_usable': self.is_usable,
            'is_near_limit': self.is_near_storage_limit,
            'is_full': self.is_storage_full,
            'plan_type': self.plan_type,
            'last_used_at': self.last_used_at.isoformat() if self.last_used_at else None,
            'created_at': self.created_at.isoformat()
        }


class CloudinaryUsageLog(db.Model):
    """Log of Cloudinary usage for monitoring and analytics"""
    __tablename__ = 'cloudinary_usage_logs'
    
    id = db.Column(db.Integer, primary_key=True)
    account_id = db.Column(db.Integer, db.ForeignKey('cloudinary_accounts.id'), nullable=False)
    
    # Usage data
    operation_type = db.Column(db.String(50), nullable=False)  # upload, delete, transform
    resource_count = db.Column(db.Integer, default=1)  # Number of resources affected
    data_size_mb = db.Column(db.Float, default=0.0)  # Size of data processed
    
    # Context information
    manga_id = db.Column(db.Integer, db.ForeignKey('manga.id'))
    chapter_id = db.Column(db.Integer, db.ForeignKey('chapters.id'))
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    
    # Metadata
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    success = db.Column(db.Boolean, default=True)
    error_message = db.Column(db.Text)
    
    # Relationships
    account = db.relationship('CloudinaryAccount', backref='usage_logs')
    manga = db.relationship('Manga', backref='cloudinary_logs')
    chapter = db.relationship('Chapter', backref='cloudinary_logs')


class CloudinaryAccountManager:
    """Manager class for Cloudinary account operations"""
    
    @staticmethod
    def create_account(name, cloud_name, api_key, api_secret, storage_limit_mb=25600, is_primary=False, plan_type='free'):
        """Create a new Cloudinary account"""
        
        # If this is set as primary, unset other primary accounts
        if is_primary:
            CloudinaryAccount.query.filter_by(is_primary=True).update({'is_primary': False})
        
        # Calculate priority order
        max_priority = db.session.query(db.func.max(CloudinaryAccount.priority_order)).scalar() or 0
        
        account = CloudinaryAccount()
        account.name = name
        account.cloud_name = cloud_name
        account.api_key = api_key
        account.api_secret = api_secret
        account.storage_limit_mb = storage_limit_mb
        account.is_primary = is_primary
        account.priority_order = max_priority + 1
        account.plan_type = plan_type
        account.is_active = True
        
        db.session.add(account)
        db.session.commit()
        
        logging.info(f"Created new Cloudinary account: {name} ({cloud_name})")
        return account
    
    @staticmethod
    def get_available_account():
        """Get the next available account for upload"""
        
        # Try primary account first
        primary_account = CloudinaryAccount.query.filter_by(
            is_primary=True, 
            is_active=True
        ).first()
        
        if primary_account and primary_account.is_usable:
            primary_account.mark_as_used()
            return primary_account
        
        # If primary is not available, try other accounts by priority
        available_accounts = CloudinaryAccount.query.filter_by(
            is_active=True
        ).order_by(CloudinaryAccount.priority_order).all()
        
        for account in available_accounts:
            if account.is_usable:
                account.mark_as_used()
                return account
        
        # No available accounts
        logging.warning("No available Cloudinary accounts found!")
        return None
    
    @staticmethod
    def switch_to_next_account():
        """Switch to the next available account when current is full"""
        current_account = CloudinaryAccountManager.get_current_account()
        
        if current_account and current_account.is_storage_full:
            # Deactivate current account
            current_account.is_active = False
            db.session.commit()
            
            logging.info(f"Account {current_account.name} is full, switching to next available account")
            
        # Get next available account
        next_account = CloudinaryAccountManager.get_available_account()
        
        if next_account:
            logging.info(f"Switched to account: {next_account.name}")
            return next_account
        else:
            logging.error("No available Cloudinary accounts for switching!")
            return None
    
    @staticmethod
    def get_current_account():
        """Get the current active account (last used)"""
        return CloudinaryAccount.query.filter_by(
            is_active=True
        ).order_by(desc(CloudinaryAccount.last_used_at)).first()
    
    @staticmethod
    def get_account_statistics():
        """Get overall statistics for all accounts"""
        accounts = CloudinaryAccount.query.all()
        
        if not accounts:
            return {
                'total_accounts': 0,
                'usable_accounts': 0,
                'total_storage_used_mb': 0,
                'total_storage_limit_mb': 0,
                'overall_usage_percentage': 0,
                'accounts_by_status': {
                    'active': 0,
                    'full': 0,
                    'inactive': 0
                }
            }
        
        total_accounts = len(accounts)
        usable_accounts = sum(1 for account in accounts if account.is_usable)
        total_storage_used = sum(account.storage_used_mb for account in accounts)
        total_storage_limit = sum(account.storage_limit_mb for account in accounts)
        
        overall_usage_percentage = 0
        if total_storage_limit > 0:
            overall_usage_percentage = (total_storage_used / total_storage_limit) * 100
        
        # Count accounts by status
        accounts_by_status = {
            'active': sum(1 for a in accounts if a.is_active and a.is_usable),
            'full': sum(1 for a in accounts if a.is_storage_full),
            'inactive': sum(1 for a in accounts if not a.is_active)
        }
        
        return {
            'total_accounts': total_accounts,
            'usable_accounts': usable_accounts,
            'total_storage_used_mb': total_storage_used,
            'total_storage_limit_mb': total_storage_limit,
            'overall_usage_percentage': overall_usage_percentage,
            'accounts_by_status': accounts_by_status,
            'accounts': [account.to_dict() for account in accounts]
        }
    
    @staticmethod
    def refresh_usage_stats():
        """Refresh usage statistics for all active accounts"""
        import cloudinary
        import cloudinary.api
        
        accounts = CloudinaryAccount.query.filter_by(is_active=True).all()
        updated_accounts = 0
        
        for account in accounts:
            try:
                # Configure Cloudinary for this account
                cloudinary.config(
                    cloud_name=account.cloud_name,
                    api_key=account.api_key,
                    api_secret=account.api_secret
                )
                
                # Get usage data from Cloudinary API
                result = cloudinary.api.usage()
                
                # Update account statistics
                if 'storage' in result:
                    storage_bytes = result['storage']['usage']
                    storage_mb = storage_bytes / (1024 * 1024)
                    account.update_usage_stats(storage_mb=storage_mb)
                
                if 'bandwidth' in result:
                    bandwidth_bytes = result['bandwidth']['usage']
                    bandwidth_mb = bandwidth_bytes / (1024 * 1024)
                    account.update_usage_stats(bandwidth_mb=bandwidth_mb)
                
                if 'transformations' in result:
                    transformations = result['transformations']['usage']
                    account.update_usage_stats(transformations=transformations)
                
                updated_accounts += 1
                
            except Exception as e:
                logging.warning(f"Failed to refresh stats for account {account.name}: {e}")
                continue
        
        logging.info(f"Refreshed usage statistics for {updated_accounts} Cloudinary accounts")
        return updated_accounts
    
    @staticmethod
    def log_operation(account, operation_type, manga_id=None, chapter_id=None, user_id=None, 
                     resource_count=1, data_size_mb=0, success=True, error_message=None):
        """Log a Cloudinary operation for monitoring"""
        
        usage_log = CloudinaryUsageLog()
        usage_log.account_id = account.id
        usage_log.operation_type = operation_type
        usage_log.manga_id = manga_id
        usage_log.chapter_id = chapter_id
        usage_log.user_id = user_id
        usage_log.resource_count = resource_count
        usage_log.data_size_mb = data_size_mb
        usage_log.success = success
        usage_log.error_message = error_message
        
        db.session.add(usage_log)
        db.session.commit()
        
        logging.info(f"Logged {operation_type} operation for account {account.name}: "
                    f"success={success}, size={data_size_mb:.1f}MB")
    
    @staticmethod
    def cleanup_inactive_accounts():
        """Remove or archive accounts that haven't been used for a long time"""
        cutoff_date = datetime.utcnow() - timedelta(days=90)  # 90 days
        
        inactive_accounts = CloudinaryAccount.query.filter(
            CloudinaryAccount.last_used_at < cutoff_date,
            CloudinaryAccount.is_active == True
        ).all()
        
        for account in inactive_accounts:
            account.is_active = False
            db.session.commit()
            logging.info(f"Deactivated inactive account: {account.name}")
        
        return len(inactive_accounts)
